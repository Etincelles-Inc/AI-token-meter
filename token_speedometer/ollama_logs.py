"""Read existing Ollama native timing lines. No proxy, settings edit or engine restart."""
import ctypes
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from .adapters import fetch, observation
from .capabilities import reported
from .state import empty

MAX_READ=256*1024
MAX_LINE=16*1024
NO_RESIDENT=object()
LOOKUP_TIMEOUT=object()
TASK=re.compile(rb'^slot\s+print_timing:\s+id\s+(\d{1,20})\s*\|\s*task\s+(\d{1,20})\s*\|')
TASK_START=re.compile(rb'^slot\s+launch_slot_:\s+id\s+(\d{1,20})\s*\|\s*task\s+(\d{1,20})\s*\|'
                      rb'\s*processing task, is_child = 0\s*$')
RUNNER_START=re.compile(rb'^time=\S+ level=INFO source=(?:server|sched)\.go:\d+ msg="(?:using llama-server for model|loaded runners)" ')
LIVE_WRITE=re.compile(
    rb'^slot\s+print_timing:\s+id\s+\d+\s*\|\s*task\s+\d+\s*\|\s*'
    rb'n_gen\s*=\s*(\d{1,20}),\s*tg\s*=\s*(\d+(?:\.\d+)?) t/s,\s*'
    rb'tg_3s\s*=\s*(\d+(?:\.\d+)?) t/s\s*$')
TIMING=re.compile(
    r'^slot\s+print_timing:\s+id\s+\d+\s*\|\s*task\s+\d+\s*\|\s*'
    r'(?P<phase>prompt eval|eval) time\s*=\s*(?P<ms>\d+(?:\.\d+)?) ms\s*/\s*'
    r'(?P<count>\d+) tokens\s*\(\s*\d+(?:\.\d+)? ms per token,\s*'
    r'(?P<rate>\d+(?:\.\d+)?) tokens per second\)\s*$')

def timing_line(raw):
    """Ignore all arbitrary log text. Never derive throughput from HTTP latency."""
    if not isinstance(raw,bytes) or len(raw)>MAX_LINE:return None
    live=LIVE_WRITE.fullmatch(raw)
    if live:
        # The latest interval can exceed three seconds on a slow model.
        if int(live[1])>1 and all(0<float(rate)<=1e12 for rate in live.group(2,3)):
            return ('live_write',float(live[3]))
        return None
    try:match=TIMING.fullmatch(raw.decode('ascii').rstrip('\r\n'))
    except UnicodeDecodeError:return None
    if not match:return None
    if len(match['count'])>20:return None
    duration=float(match['ms']);count=int(match['count']);rate=float(match['rate'])
    if not all(math.isfinite(x) for x in (duration,rate)) or count<=0 or rate>1e12:return None
    # Clear the previous Write without counting the runner's one-token placeholder.
    if match['phase']=='eval' and count==1:return ('write',None)
    if duration<=0:return None
    # Copy the native printed rate. Decode accounting can exclude the first token.
    return ('read' if match['phase']=='prompt eval' else 'write',rate)

def _process_path(pid):
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];api.OpenProcess.restype=ctypes.c_void_p
    api.QueryFullProcessImageNameW.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_uint32)]
    api.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=api.OpenProcess(0x1000,False,pid)
    if not handle:return None
    try:
        size=ctypes.c_uint32(32768);buffer=ctypes.create_unicode_buffer(size.value)
        return Path(buffer.value) if api.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)) else None
    finally:api.CloseHandle(handle)

def windows_binding(folder,connections):
    """Bind the documented desktop log to its actual listener PID, not an assumed port."""
    if os.name!='nt':return None
    pid_file=folder/'ollama.pid'
    if folder.is_symlink() or pid_file.is_symlink() or not pid_file.is_file():return None
    with pid_file.open('rb') as stream:raw=stream.read(33)
    if len(raw)>32 or not raw.strip().isdigit():return None
    pid=int(raw)
    if not 0<pid<=0xffffffff:return None
    executable=_process_path(pid)
    if executable is None or executable.name.lower()!='ollama.exe':return None
    from .discovery import listening_addresses
    listeners=set()
    for host,port,owner in listening_addresses(include_pid=True):
        if owner==pid:
            address=ipaddress.ip_address(host)
            if address.is_loopback or address.is_unspecified:
                listeners.add((str(address),port))
    sources=[]
    for c in connections:
        try:
            u=urlsplit(c.get('upstream',''))
            port=u.port if u.port is not None else 80
        except ValueError:continue
        host='127.0.0.1' if u.hostname=='localhost' else u.hostname
        wildcard='::' if host=='::1' else '0.0.0.0'
        if (c.get('engine')=='Ollama' and c.get('online') and u.scheme=='http' and
            u.hostname in ('localhost','127.0.0.1','::1') and u.username is None and u.password is None and
            u.path in ('','/') and not u.query and not u.fragment and
            ((host,port) in listeners or (wildcard,port) in listeners)):sources.append(c['upstream'])
    if not sources:return None
    # Multiple unrelated API listener ports cannot be attributed to one log safely.
    if len({urlsplit(s).port or 80 for s in sources})!=1:return None
    return (sources[0],pid)

def running_model(upstream):
    """Distinguish an explicitly empty list after unload from a failed lookup."""
    try:
        url=urlsplit(upstream)
        if (url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1','::1') or
                url.username is not None or url.password is not None or url.path not in ('','/') or
                url.query or url.fragment or url.port==0):
            return None
        host='[::1]' if url.hostname=='::1' else '127.0.0.1'
        # Reuse discovery's direct connection without credentials, redirects or proxies.
        result=json.loads(fetch(f'http://{host}:{url.port or 80}/api/ps',{'_discovery':True},timeout=.5))
        rows=result.get('models') if isinstance(result,dict) else None
        if not isinstance(rows,list):return None
        if not rows:return NO_RESIDENT
        if len(rows)>1:return ''
        row=rows[0]
        if not isinstance(row,dict):return None
        name=row.get('name') or row.get('model')
        if (isinstance(name,str) and 0<len(name)<=1024 and name.isprintable() and
                name==name.strip() and row.get('model',name)==name):
            return name
    except OSError as error:
        if isinstance(getattr(error,'reason',error),TimeoutError):return LOOKUP_TIMEOUT
    except (ValueError,RecursionError,http.client.HTTPException):
        pass
    return None

def shared_reader(path):
    """Allow Ollama to append/rotate/delete its own log while we read."""
    if os.name!='nt':return path.open('rb')
    import msvcrt
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,
                             ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
    api.CreateFileW.restype=ctypes.c_void_p
    handle=api.CreateFileW(str(path),0x80000000,7,None,3,0x80,None)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except Exception:
        api.CloseHandle.argtypes=[ctypes.c_void_p];api.CloseHandle(handle);raise
    return os.fdopen(fd,'rb')

class LogTail:
    def __init__(self,path):
        self.path=Path(path);self.identity=None;self.position=0;self.started=False
        self.partial=b'';self.dropping=False;self.runner_changed=False;self.boundary=0
    def read(self,*,with_tasks=False):
        self.runner_changed=False;self.boundary=0
        if self.path.is_symlink():return []
        with shared_reader(self.path) as stream:
            stat=os.fstat(stream.fileno());identity=(stat.st_dev,stat.st_ino)
            if not self.started:
                self.started=True;self.identity=identity;self.position=stat.st_size
                if stat.st_size:
                    stream.seek(stat.st_size-1);self.dropping=stream.read(1)!=b'\n'
                return []  # Old requests never become new readings at startup.
            if identity!=self.identity or stat.st_size<self.position:
                self.runner_changed=True
                self.identity=identity;self.position=0;self.partial=b'';self.dropping=False
            if stat.st_size-self.position>MAX_READ:
                # Keep the latest bounded tail; never replay a long stale backlog as live work.
                self.runner_changed=True
                self.position=stat.st_size-MAX_READ;self.partial=b'';self.dropping=True
            stream.seek(self.position);data=stream.read(MAX_READ);self.position=stream.tell()
        results=[]
        for fragment in data.splitlines(keepends=True):
            finished=fragment.endswith(b'\n')
            if self.dropping:
                if finished:self.dropping=False
                continue
            if len(self.partial)+len(fragment)>MAX_LINE:
                self.partial=b'';self.dropping=not finished;continue
            self.partial+=fragment
            if finished:
                if RUNNER_START.match(self.partial):
                    self.runner_changed=True
                    self.boundary=len(results)
                start=TASK_START.fullmatch(self.partial) if with_tasks else None
                if start:
                    results.append(('start',None,start.groups()))
                else:
                    value=timing_line(self.partial)
                    if value and with_tasks:
                        task=TASK.match(self.partial)
                        results.append((*value,task.groups() if task else None))
                    elif value:results.append(value)
                self.partial=b''
        return results

class OllamaLogFeed:
    def __init__(self,store,folder=None,resolver=windows_binding,model_lookup=running_model):
        if folder is None and os.name=='nt':
            from .windows_paths import known_folder
            folder=known_folder('local')/'Ollama'
        self.folder=Path(folder) if folder is not None else None
        self.store=store;self.resolver=resolver;self.model_lookup=model_lookup
        self.inflight={}
        self.bound=None;self.tail=None;self.value=None;self.epoch=None
        self.note='No supported native Ollama log feed attached.'
    def close(self):
        self.inflight.clear()
        self.bound=None;self.tail=None;self.value=None;self.epoch=None
        self.note='Native Ollama log monitoring is disabled.'
    def update(self,connections,now):
        if self.folder is None:return
        try:
            binding=self.resolver(self.folder,connections)
            path=self.folder/'server.log'
            if binding is None or not path.is_file() or path.is_symlink():
                self.close();self.note='Waiting for a supported local Ollama desktop log and verified listener.';return
            if binding!=self.bound or self.epoch!=self.store.epoch:
                self.inflight.clear()
                self.bound=binding;self.epoch=self.store.epoch;self.tail=LogTail(path);self.value=None
                self.note='Attached to the Ollama timing log. Waiting for a new reading.'
            readings=self.tail.read(with_tasks=True)
            if self.tail.runner_changed:
                self.value=None;self.inflight.clear()
            self.inflight={k:v for k,v in self.inflight.items() if now<=v[1]}
            if not readings:return
            # The current resident list cannot identify timings before a runner change.
            # Keep only the latest runner's phases, or show the earlier ones unassigned
            # if the new runner has not emitted any timings yet.
            boundary=self.tail.boundary
            resident=None if boundary==len(readings) else self.model_lookup(binding[0])
            readings=readings[boundary:] or readings
            if resident is None:self.inflight.clear()
            elif resident=='':
                # A simultaneous second runner breaks a previous single-model match.
                self.inflight={k:(None,v[1]) for k,v in self.inflight.items()}
            finishing=resident is NO_RESIDENT or resident is LOOKUP_TIMEOUT
            # Several completions can arrive in one poll. Keep each real rate distinct.
            seen=set()
            for phase,rate,task in readings:
                live=phase=='live_write'
                model=None if finishing else resident
                if phase=='start':
                    # A reused slot identifies a new request, even if the task ID repeats.
                    self.inflight={k:v for k,v in self.inflight.items() if k[0]!=task[0]}
                prior=self.inflight.get(task)
                # During --keepalive 0s, /api/ps can also block until unload completes.
                # Only a recent identity for the exact task can survive that transition.
                if prior:
                    if finishing:
                        model=prior[0]
                    elif model and model!=prior[0]:
                        # Conflicting identity must also exclude the remaining phases.
                        self.inflight[task]=(None,prior[1])
                        model=None
                if (live or phase=='start') and (model or resident=='') and task and not finishing:
                    if len(self.inflight)>=24 and task not in self.inflight:
                        self.inflight.pop(next(iter(self.inflight)))
                    # Cold prefill can take much longer than the live reporting interval.
                    self.inflight[task]=(model or None,now+(120 if phase=='start' else 12))
                elif phase=='write':
                    self.inflight.pop(task,None)
                label=model or ('Multiple models loaded' if model=='' else 'Model unavailable')
                if self.value and (self.value['model']!=label or (not model and not seen)
                                   or (model and self.value['model_attribution']=='unconfirmed')):
                    self.value=None
                message=('Model inferred from the only model loaded in Ollama.' if model else
                         'Live rates only. History is paused until one model can be identified.')
                if phase=='start':
                    self.value=None
                    pending=empty('Ollama received a request. Waiting for native timing.' if model
                                  else 'Waiting for Ollama timing. History is paused until the model is known.')
                    pending.update(engine='ollama',model=label,online=True,upstream=binding[0],
                                   observed_at=now,model_attribution='sole_loaded' if model else 'unconfirmed')
                    self.store.observe(pending,epoch=self.epoch)
                    self.note=pending['message']
                    continue
                if live:
                    phase='write'
                    self.value=None
                elif self.value and self.value['write'].get('live'):
                    self.value=None
                if phase in seen or (not model and phase=='read' and 'write' in seen):
                    now=math.nextafter(now,math.inf);seen.clear()
                    if not model:self.value=None
                seen.add(phase)
                event=observation(rate if phase=='read' else None,rate if phase=='write' else None,
                    'ollama',label,'Ollama native runner log / latest phase',now)
                other='write' if phase=='read' else 'read'
                if rate is None:
                    event[phase].update(kind='Awaiting timing',updated_at=None)
                if self.value:
                    event[other]=dict(self.value[other]);event[other]['new']=False
                else:
                    event[other]=empty()[other]
                event.update(upstream=binding[0],observed_at=now,message=message,
                             model_attribution='sole_loaded' if model else 'unconfirmed')
                if model and finishing:
                    event.update(model_attribution='live_task',message='Final timing matched the model identified during this request.')
                if live:
                    event['write'].update(kind='Live / recent interval',live=True,requests=0)
                    event['read']['kind']='Awaiting prompt timing'
                    event['message']=('Generating. Graphs and summaries update when the reply finishes.' if model
                                      else 'Generating. History is paused until one model can be identified.')
                event['capabilities']=reported('Ollama native runner log',event['read']['rate'] is not None,event['write']['rate'] is not None,live_write=live)
                self.value=event;self.store.observe(event,epoch=self.epoch)
                self.note=event['message']
        except (OSError,ValueError,RuntimeError):
            self.note='Native Ollama log is unavailable; no engine or client settings were changed.'
    def report(self):return self.note
