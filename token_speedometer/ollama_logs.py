"""Read existing Ollama native timing lines. No proxy, settings edit or engine restart."""
import ctypes
import ipaddress
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from .adapters import observation
from .capabilities import reported
from .state import empty

MAX_READ=256*1024
MAX_LINE=16*1024
TIMING=re.compile(
    r'^slot\s+print_timing:\s+id\s+\d+\s*\|\s*task\s+\d+\s*\|\s*'
    r'(?P<phase>prompt eval|eval) time\s*=\s*(?P<ms>\d+(?:\.\d+)?) ms\s*/\s*'
    r'(?P<count>\d+) tokens\s*\(\s*\d+(?:\.\d+)? ms per token,\s*'
    r'(?P<rate>\d+(?:\.\d+)?) tokens per second\)\s*$')

def timing_line(raw):
    """Ignore all arbitrary log text. Never derive throughput from HTTP latency."""
    if not isinstance(raw,bytes) or len(raw)>MAX_LINE:return None
    try:match=TIMING.fullmatch(raw.decode('ascii').rstrip('\r\n'))
    except UnicodeDecodeError:return None
    if not match:return None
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
    ports=set()
    for host,port,owner in listening_addresses(include_pid=True):
        if owner==pid:
            address=ipaddress.ip_address(host)
            if address.is_loopback or address.is_unspecified:ports.add(port)
    sources=[]
    for c in connections:
        try:u=urlsplit(c.get('upstream',''))
        except ValueError:continue
        if (c.get('engine')=='Ollama' and c.get('online') and u.scheme=='http' and
            u.hostname in ('localhost','127.0.0.1','::1') and not u.username and not u.password and
            (u.port or 80) in ports):sources.append(c['upstream'])
    if not sources:return None
    # Multiple unrelated API listener ports cannot be attributed to one log safely.
    if len({urlsplit(s).port or 80 for s in sources})!=1:return None
    return (sources[0],pid)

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
        self.partial=b'';self.dropping=False
    def read(self):
        if self.path.is_symlink():return []
        with shared_reader(self.path) as stream:
            stat=os.fstat(stream.fileno());identity=(stat.st_dev,stat.st_ino)
            if not self.started:
                self.started=True;self.identity=identity;self.position=stat.st_size
                if stat.st_size:
                    stream.seek(stat.st_size-1);self.dropping=stream.read(1)!=b'\n'
                return []  # Old requests never become new readings at startup.
            if identity!=self.identity or stat.st_size<self.position:
                self.identity=identity;self.position=0;self.partial=b'';self.dropping=False
            if stat.st_size-self.position>MAX_READ:
                # Keep the latest bounded tail; never replay a long stale backlog as live work.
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
                value=timing_line(self.partial);self.partial=b''
                if value:results.append(value)
        return results

class OllamaLogFeed:
    def __init__(self,store,folder=None,resolver=windows_binding):
        if folder is None and os.name=='nt':
            from .windows_paths import known_folder
            folder=known_folder('local')/'Ollama'
        self.folder=Path(folder) if folder is not None else None
        self.store=store;self.resolver=resolver;self.bound=None;self.tail=None;self.value=None;self.epoch=None
        self.note='No supported native Ollama log feed attached.'
    def close(self):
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
                self.bound=binding;self.epoch=self.store.epoch;self.tail=LogTail(path);self.value=None
            self.note='Attached to existing Ollama native timing log; waiting for new supported timing lines.'
            for phase,rate in self.tail.read():
                event=observation(rate if phase=='read' else None,rate if phase=='write' else None,
                    'ollama','Model not identified by native log','Ollama native runner log / latest phase',now)
                if rate is None:
                    event[phase].update(kind='Awaiting timing',updated_at=None)
                if self.value:
                    other='write' if phase=='read' else 'read';event[other]=dict(self.value[other]);event[other]['new']=False
                event.update(upstream=binding[0],observed_at=now,
                    message='Native Ollama runner phases; model attribution unavailable. These can differ from API response timing.')
                event['capabilities']=reported('Ollama native runner log',event['read']['rate'] is not None,event['write']['rate'] is not None)
                self.value=event;self.store.observe(event,epoch=self.epoch)
                self.note='Receiving native Ollama phase rates without client connection changes.'
        except (OSError,ValueError,RuntimeError):
            self.note='Native Ollama log is unavailable; no engine or client settings were changed.'
    def report(self):return self.note
