"""Read LM Studio's supported native prediction statistics, without a proxy."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from urllib.parse import urlsplit
from .adapters import lmstudio_timing
from .windows_job import spawn_subscriber

MAX_EVENT=4*1024*1024

def find_cli():
    name="lms.exe" if os.name=="nt" else "lms"
    paths=[Path.home()/".lmstudio/bin"/name,Path.home()/".cache/lm-studio/bin"/name]
    if os.name=="nt":
        from .windows_paths import known_folder
        paths.append(known_folder("local")/"lm-studio/bin"/name)
        local=known_folder("local")/"Programs/LM Studio"
        paths += [local/"resources/app/.webpack"/name,local/"resources/app/.webpack/lms"/name]
    located=shutil.which(name)
    if located:paths.append(Path(located))
    return next((p.resolve() for p in paths if p.is_file()),None)

def event_timing(event,upstream,now=None):
    """Only numeric stats/model identity leave this function; IO text is discarded."""
    if not isinstance(event,dict):return None
    data=event.get("data")
    if not isinstance(data,dict) or data.get("type")!="llm.prediction.output":return None
    stats=data.get("stats");model=data.get("modelIdentifier")
    if not isinstance(stats,dict) or not isinstance(model,str) or not 0<len(model)<=1024:return None
    speed=stats.get("tokensPerSecond")
    if speed is None:speed=stats.get("tokens_per_second")
    count=stats.get("predictedTokensCount",stats.get("predicted_tokens_count"))
    timing={"tokens_per_second":speed,"total_output_tokens":count}
    value=lmstudio_timing({"model":model,"stats":timing},"lmstudio","",time.monotonic() if now is None else now)
    if value is None or not value["capabilities"]["write"]:return None
    value.update(upstream=upstream,observed_at=time.monotonic() if now is None else now)
    if value["write"]["rate"] is not None:
        value["write"]["kind"]="LM Studio native events / last request"
    value["message"]="Automatically connected to LM Studio prediction statistics. Native Read timing is unavailable."
    return value

class StudioEvents:
    def __init__(self,store,locator=find_cli,popen=spawn_subscriber):
        self.store=store;self.locator=locator;self.popen=popen;self.feeds={};self.next_retry={};self.note="No native LM Studio stream connected."
    def update(self,connections):
        wanted={}
        for c in connections:
            base=c.get("upstream","")
            try:u=urlsplit(base)
            except ValueError:continue
            if c.get("engine")=="LM Studio" and c.get("online") and u.scheme=="http" and u.hostname in ("localhost","127.0.0.1","::1") and not u.username and not u.password:
                wanted[base]=u.port or 80
        for base in list(self.feeds):
            item=self.feeds[base]
            if base not in wanted or item["process"].poll() is not None:
                self._stop(base);self.next_retry[base]=time.monotonic()+15
                self.note="Native LM Studio event connection ended; retrying supported access."
        for base,port in list(wanted.items())[:4]:
            if base in self.feeds or time.monotonic()<self.next_retry.get(base,0):continue
            cli=self.locator()
            if cli is None:self.note="LM Studio CLI not found; native-event integration is unavailable.";self.next_retry[base]=time.monotonic()+30;continue
            try:
                # Explicit port avoids the CLI's default find-or-start behavior. Never start/restart a daemon.
                args=[str(cli),"log","stream","--source","model","--filter","output","--json","--stats","--port",str(port)]
                process=self.popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
                item={"process":process,"stop":threading.Event(),"epoch":self.store.epoch}
                self.feeds[base]=item
                item["thread"]=threading.Thread(target=self._read,args=(base,item),daemon=True,name="lmstudio-native-stats")
                item["thread"].start();self.note="LM Studio native prediction stream attached."
            except OSError:self.note="LM Studio event subscription could not start.";self.next_retry[base]=time.monotonic()+30
    def _read(self,base,item):
        stream=item["process"].stdout
        try:
            while not item["stop"].is_set():
                line=stream.readline(MAX_EVENT+1)
                if not line:break
                if len(line)>MAX_EVENT:
                    while line and not line.endswith(b"\n") and not item["stop"].is_set():line=stream.readline(65536)
                    continue
                try:value=event_timing(json.loads(line),base)
                except (ValueError,UnicodeDecodeError,TypeError):continue
                if value and not item["stop"].is_set():self.store.observe(value,epoch=item["epoch"])
        except (OSError,ValueError):pass
        finally:stream.close()
    def _stop(self,base):
        item=self.feeds.pop(base);item["stop"].set();process=item["process"]
        if process.poll() is None:
            try:process.terminate();process.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):
                try:process.kill()
                except OSError:pass
        job=getattr(process,"_etincelles_job",None)
        if job:job.close()
        item["thread"].join(timeout=.5)
    def close(self):
        for base in list(self.feeds):self._stop(base)
    def report(self):return self.note
