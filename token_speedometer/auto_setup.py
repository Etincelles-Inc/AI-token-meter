"""Opt-in integrations. Exact scalar edits, recovery records, and native event feeds."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
from urllib.parse import urlsplit
from .config import data_dir
from .lmstudio_events import StudioEvents
from .metrics_setup import MetricsShortcuts, sha
from .ollama_logs import OllamaLogFeed

OWNER="etincelles-automatic-setup-v1"

def local_origin(url):
    try:
        u=urlsplit(url)
        if u.scheme!="http" or u.hostname not in ("localhost","127.0.0.1","::1") or u.username or u.password or u.path not in ("","/") or u.query or u.fragment:return None
        return ("loopback",u.port or 80)
    except (ValueError,TypeError):return None

def digest(data):return hashlib.sha256(data).hexdigest()

def atomic(path,data,expected=None):
    if expected is not None and digest(path.read_bytes())!=expected:raise RuntimeError("Settings changed during setup; left untouched.")
    fd,name=tempfile.mkstemp(prefix=".etincelles-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:stream.write(data)
        if expected is not None and digest(path.read_bytes())!=expected:raise RuntimeError("Settings changed during setup; left untouched.")
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)

def continue_fields(raw):
    """Return only concrete Ollama URL scalars; preserve every other byte."""
    import yaml
    if len(raw)>1024*1024:raise ValueError("Client settings exceed the supported size.")
    text=raw.decode("utf-8")
    if any(isinstance(t,(yaml.tokens.AnchorToken,yaml.tokens.AliasToken,yaml.tokens.TagToken)) for t in yaml.scan(text)):
        raise ValueError("Advanced YAML references/tags are left untouched.")
    yaml.safe_load(text)  # Reject unsupported construction before considering any edit.
    root=yaml.compose(text,Loader=yaml.SafeLoader)
    def mapping(node):
        if not isinstance(node,yaml.MappingNode):return {}
        result={}
        for key,value in node.value:
            if not isinstance(key,yaml.ScalarNode) or key.value in result:raise ValueError("Ambiguous settings keys.")
            result[key.value]=value
        return result
    models=mapping(root).get("models")
    if not isinstance(models,yaml.SequenceNode):return text,[]
    fields=[]
    for index,node in enumerate(models.value):
        entry=mapping(node);provider=entry.get("provider");base=entry.get("apiBase")
        if not isinstance(provider,yaml.ScalarNode) or provider.value!="ollama":continue
        identity=digest(json.dumps({k:entry[k].value for k in ("name","title","provider","model") if k in entry and isinstance(entry[k],yaml.ScalarNode)},sort_keys=True).encode())
        if base is None:
            if node.flow_style or models.flow_style:continue
            key=next(k for k,v in node.value if k.value=="provider")
            end=text.find("\n",provider.end_mark.index)
            position=len(text) if end<0 else end+1
            newline="\r\n" if "\r\n" in text else "\n"
            leading=newline if end<0 else ""
            fields.append({"index":index,"identity":identity,"value":"http://127.0.0.1:11434","start":position,"end":position,
                "missing":True,"leading":leading,"prefix":leading+" "*key.start_mark.column+"apiBase: ","suffix":newline})
            continue
        if not isinstance(base,yaml.ScalarNode) or base.tag!="tag:yaml.org,2002:str" or not local_origin(base.value):continue
        fields.append({"index":index,"identity":identity,"value":base.value,"start":base.start_mark.index,"end":base.end_mark.index})
    return text,fields

class AutomaticSetup:
    def __init__(self,store,home=None,folder=None,lifecycle=True):
        from .managed_install import identity, integration_home
        from .lifecycle import ShutdownSignal
        info=identity()
        if home is None and info:home=integration_home(info)
        self.home=Path(home) if home else Path.home();self.folder=Path(folder) if folder else data_dir()
        self.native_only=store.native_only
        self.path=self.folder/"automatic-setup.json";self.lock=threading.RLock();self.closed=False;self.next_scan=0
        self._guard=None;self.proxies={};self.removing=False
        self.shutdown=None
        self.entries=[];self.shortcut_entries=[];self.metrics_next=0;self.messages=[];self.events=StudioEvents(store)
        self.ollama_logs=OllamaLogFeed(store,folder=self.home/"native-logs" if home is not None else None)
        self.shortcuts=MetricsShortcuts([self.home/"Desktop",self.home/"StartMenu"] if info and info["test_only"] else ([] if home is not None else None))
        if self.path.exists():
            value=json.loads(self.path.read_text(encoding="utf-8"))
            if value.get("owner")!=OWNER:raise RuntimeError("Automatic setup record belongs to another application.")
            self.entries=value.get("entries",[])
            self.shortcut_entries=value.get("shortcuts",[])
        self.shutdown=ShutdownSignal(self.folder) if lifecycle else None
    def _claim(self):
        if self._guard is not None:return True
        if self.home!=Path.home():folder=self.home/".integration-lock"
        elif os.name=="nt":
            from .windows_paths import known_folder
            folder=known_folder("local")/"Etincelles/TokenMeter/Integrations"
        else:folder=self.home/".cache/etincelles-token-meter"
        folder.mkdir(parents=True,exist_ok=True)
        guard=(folder/"setup.lock").open("a+b")
        try:
            guard.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(guard.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            if guard.seek(0,2)==0:guard.write(b"0");guard.flush()
            self._guard=guard;return True
        except OSError:
            guard.close();self.messages.append("Another Token Meter instance manages automatic client setup.");return False
    def _capture_url(self,original,source,config):
        if original not in self.proxies:
            if len(self.proxies)>=8:raise RuntimeError("Too many distinct client endpoints for automatic setup.")
            from .proxy import CaptureProxy
            target={**config,"backend":"ollama","model":"","upstream":original,"_timing_source":source}
            if local_origin(original)!=local_origin(config.get("upstream")):target["auth_env"]=""
            proxy=CaptureProxy(lambda:dict(target),self.events.store,0)
            proxy.start();self.proxies[original]=proxy
        return "http://127.0.0.1:"+str(self.proxies[original].port)
    def reset(self):
        with self.lock:
            self.events.close();self.ollama_logs.close();self.recover()
            for proxy in self.proxies.values():proxy.close()
            self.proxies={}
    def _save(self):
        self.folder.mkdir(parents=True,exist_ok=True)
        atomic(self.path,(json.dumps({"owner":OWNER,"entries":self.entries,"shortcuts":self.shortcut_entries},indent=2)+"\n").encode())
    def _client(self):
        folder=self.home/".continue"
        # A current YAML config takes precedence over the deprecated JSON format.
        path=folder/"config.yaml"
        if not path.exists():path=folder/"config.json"
        if folder.is_symlink() or not path.is_file() or path.is_symlink() or path.resolve().parent!=folder.resolve():return None
        return path
    def restore_all(self):
        with self.lock:
            from .package_identity import is_store_install
            if self.native_only or is_store_install():
                self.events.close();self.ollama_logs.close()
                return
            if not self._claim():return
            self.recover()
            self.shortcut_entries=self.shortcuts.restore(self.shortcut_entries)
            if self.path.exists():self._save()
    def enable_metrics(self):
        from .package_identity import is_store_install
        if self.native_only or is_store_install():return
        for row in self.shortcuts.proposals():
            if any(e["path"]==row["path"] for e in self.shortcut_entries):continue
            entry={"path":row["path"],"target":row["target"],"before_hash":sha(row["args"]),"after_hash":sha(row["new"])}
            self.shortcut_entries.append(entry);self._save()
            self.shortcuts.write(row,row["new"],entry["before_hash"])
        if self.shortcut_entries:self.messages.append("Metrics enabled in supported llama.cpp shortcuts for the next engine start. Running engines were not restarted.")
    def recover(self):
        """Restore only our URL replacements; never overwrite independent customer edits."""
        with self.lock:
            if not self.entries:return
            from .package_identity import is_store_install
            if self.native_only or is_store_install():
                self.messages.append("External-change records need separate review. Native monitoring leaves AI settings untouched.")
                return
            if not self._claim():return
            remaining=[]
            for item in self.entries:
                path=self._client()
                if path is None or str(path.resolve())!=item.get("path"):
                    recorded=Path(item.get("path", ""))
                    allowed=[self.home/".continue"/name for name in ("config.yaml","config.json")]
                    if recorded in allowed and not recorded.exists() and not recorded.is_symlink():
                        continue  # A removed client configuration no longer depends on capture.
                    remaining.append(item);continue
                try:
                    raw=path.read_bytes();text,fields=continue_fields(raw)
                    matches=[f for f in fields if f["identity"]==item.get("identity")]
                    field=matches[0] if len(matches)==1 else None
                    if field and field["value"]==item["after"]:
                        if item.get("missing"):
                            start=text.rfind("\n",0,field["start"])+1-len(item["leading"])
                            end=text.find("\n",field["end"]);end=len(text) if end<0 else end+1
                            if text[start:end]!=item["inserted_text"]:
                                remaining.append(item);continue
                            text=text[:start]+text[end:]
                        else:text=text[:field["start"]]+item["before_text"]+text[field["end"]:]
                        atomic(path,text.encode("utf-8"),digest(raw))
                    elif field and field["value"]==item["before"]:pass
                    elif field:
                        self.messages.append("A customer connection override was preserved; it no longer depends on this capture connection.")
                    elif any(f["value"]==item["after"] for f in fields):
                        self.messages.append("An ambiguous client setting still uses capture; its restore record was retained.")
                        remaining.append(item)
                except (OSError,ValueError,RuntimeError):remaining.append(item)
            self.entries=remaining
            if self.path.exists() or remaining:self._save()
    def tick(self,config,connections,now):
        with self.lock:
            if self.closed:return
            from .lifecycle import PENDING
            if (self.shutdown and self.shutdown.requested()) or (self.folder/PENDING).exists():
                # Restore future routing first; let requests already in capture finish.
                self.recover()
                if self.events.store.sample().get("active",0):
                    self.messages=["Removal is waiting for captured requests to finish; the AI engine was not stopped."]
                    return
                self.removing=True
                return
            enabled=config.get("automatic_setup") is True
            from .package_identity import is_store_install
            native_only=self.native_only or is_store_install()
            if enabled and native_only:self.ollama_logs.update(connections,now)
            else:self.ollama_logs.close()
            self.events.update(connections if enabled else [])
            if not enabled:
                if self.entries or self.proxies:self.reset()
                return
            if now<self.next_scan:return
            self.next_scan=now+8;self.messages=[]
            if native_only:
                self.messages.append("Removal-safe setup uses native feeds. AI client addresses, startup shortcuts and engine settings stay unchanged.")
                return
            if not self._claim():return
            if now>=self.metrics_next:
                self.metrics_next=now+300
                try:self.enable_metrics()
                except Exception:self.messages.append("A startup shortcut could not be safely configured; existing launch settings were retained.")
            origins={local_origin(c.get("upstream")):c["upstream"] for c in connections if c.get("engine")=="Ollama" and c.get("online") and local_origin(c.get("upstream"))}
            if not origins:return
            path=self._client()
            if path is None:return
            try:
                raw=path.read_bytes();text,fields=continue_fields(raw);edits=[]
                for f in fields:
                    if sum(other["identity"]==f["identity"] for other in fields)!=1:continue
                    if any(e.get("path")==str(path.resolve()) and e.get("identity")==f["identity"] for e in self.entries):continue
                    if local_origin(f["value"]) not in origins:continue
                    proxy=self._capture_url(f["value"],origins[local_origin(f["value"])],config)
                    item={"path":str(path.resolve()),"index":f["index"],"identity":f["identity"],"before":f["value"],"before_text":text[f["start"]:f["end"]],"after":proxy}
                    if f.get("missing"):
                        item.update(missing=True,leading=f["leading"],inserted_text=f["prefix"]+json.dumps(proxy)+f["suffix"])
                    edits.append((f,item))
                if not edits:return
                # Write-ahead recovery stores changed URLs only, never entire config/API keys.
                self.entries += [item for _,item in edits];self._save()
                for f,item in sorted(edits,key=lambda x:x[0]["start"],reverse=True):
                    replacement=item.get("inserted_text",json.dumps(item["after"]))
                    text=text[:f["start"]]+replacement+text[f["end"]:]
                atomic(path,text.encode("utf-8"),digest(raw))
                self.messages.append("Continue Ollama connections were connected automatically; original URLs restore on normal close.")
            except Exception:
                self.messages.append("Client settings could not be safely updated; they need integration review.")
                self.recover()
    def report(self):
        with self.lock:
            from .package_identity import is_store_install
            if self.native_only or is_store_install():
                return "\n".join(["Native monitoring", "", self.events.report(), self.ollama_logs.report(),
                    "vLLM and llama.cpp must already expose native metrics.",
                    "This edition leaves AI applications and their settings unchanged."] + self.messages)
            lines=["Automatic setup", "", "Continue URL changes: "+str(len(self.entries)),"Metrics startup shortcuts: "+str(len(self.shortcut_entries)),self.events.report(),self.ollama_logs.report()]
            return "\n".join(lines+self.messages+["Native vLLM/llama.cpp metrics need no capture connection.",
                "Metrics shortcut changes take effect at the next engine start; no running engine is restarted automatically.",
                "Other clients and advanced/imported configuration remain unchanged."])
    def close(self):
        with self.lock:
            self.closed=True;self.reset()
            if self._guard is not None:self._guard.close();self._guard=None
            if self.shutdown:self.shutdown.close()
