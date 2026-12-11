"""Enable native metrics in recognized user shortcuts; never stop an engine."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess

READ_SCRIPT=r"""
$ErrorActionPreference='Stop'
$request=[Console]::In.ReadToEnd() | ConvertFrom-Json
$shell=New-Object -ComObject WScript.Shell
$rows=@()
foreach($path in $request.paths) {
 $s=$shell.CreateShortcut([string]$path)
 if([IO.Path]::GetFileName($s.TargetPath) -ieq 'llama-server.exe') {
  $rows += [pscustomobject]@{path=[string]$path;target=$s.TargetPath;args=$s.Arguments}
 }
}
ConvertTo-Json -InputObject $rows -Compress
"""
WRITE_SCRIPT=r"""
$ErrorActionPreference='Stop'
$r=[Console]::In.ReadToEnd() | ConvertFrom-Json
$s=(New-Object -ComObject WScript.Shell).CreateShortcut([string]$r.path)
$sha=[Security.Cryptography.SHA256]::Create()
$hash=([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($s.Arguments)))).Replace('-','').ToLowerInvariant()
if($s.TargetPath -ine $r.target -or $hash -ne $r.expected) { throw 'Shortcut changed independently' }
$s.Arguments=[string]$r.args
$s.Save()
"""

def sha(value):return hashlib.sha256(value.encode("utf-8")).hexdigest()

def powershell(script,value):
    result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command","[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);"+script],input=json.dumps(value),
        text=True,encoding="utf-8",stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,
        creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise RuntimeError("Shortcut changed or is not writable.")
    return result.stdout

def argv(value):
    shell=ctypes.WinDLL("shell32");kernel=ctypes.WinDLL("kernel32")
    shell.CommandLineToArgvW.argtypes=[ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_int)]
    shell.CommandLineToArgvW.restype=ctypes.POINTER(ctypes.c_wchar_p)
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    count=ctypes.c_int();pointer=shell.CommandLineToArgvW("engine "+value,ctypes.byref(count))
    if not pointer:raise ValueError("Invalid startup arguments")
    try:return [pointer[i] for i in range(1,count.value)]
    finally:kernel.LocalFree(pointer)

class MetricsShortcuts:
    def __init__(self,roots=None):
        if roots is None and os.name=="nt":
            from .windows_paths import known_folder
            roots=[known_folder("desktop"),known_folder("roaming")/"Microsoft/Windows/Start Menu/Programs"]
        self.roots=[Path(p).resolve() for p in (roots or [])]
    def allowed(self,path):
        p=Path(path)
        return p.suffix.lower()==".lnk" and p.is_file() and not p.is_symlink() and any(p.resolve().is_relative_to(r) for r in self.roots)
    def read(self,paths=None):
        if os.name!="nt":return []
        if paths is None:
            paths=[]
            for root in self.roots:
                if root.is_dir():paths.extend(p for p in root.rglob("*.lnk") if self.allowed(p))
                if len(paths)>=256:break
        paths=[str(p) for p in paths[:256] if self.allowed(p)]
        if not paths:return []
        return json.loads(powershell(READ_SCRIPT,{"paths":paths}))
    def proposals(self):
        result=[]
        for row in self.read():
            if not Path(row["target"]).is_file():continue
            args=argv(row["args"])
            if "--metrics" in args:continue
            host=os.environ.get("LLAMA_ARG_HOST","127.0.0.1")
            for i,arg in enumerate(args):
                if arg=="--host":host=args[i+1] if i+1<len(args) else ""
                elif arg.startswith("--host="):host=arg.split("=",1)[1]
            if host not in ("localhost","127.0.0.1","::1"):continue
            new=row["args"]+" --metrics"
            if argv(new)!=args+["--metrics"]:continue
            result.append({**row,"new":new})
        return result
    def write(self,row,args,expected):
        if not self.allowed(row["path"]):raise ValueError("Shortcut is outside the approved user folders.")
        powershell(WRITE_SCRIPT,{"path":row["path"],"target":row["target"],"args":args,"expected":expected})
    def restore(self,entries):
        remaining=[]
        for entry in entries:
            try:
                rows=self.read([Path(entry["path"])])
                row=rows[0] if len(rows)==1 else None
                if row is None:
                    if not Path(entry["path"]).exists():continue
                    remaining.append(entry);continue
                if sha(row["args"])==entry["before_hash"]:continue
                if row["target"]!=entry["target"] or sha(row["args"])!=entry["after_hash"] or not row["args"].endswith(" --metrics"):
                    remaining.append(entry);continue
                self.write(row,row["args"][:-len(" --metrics")],entry["after_hash"])
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):remaining.append(entry)
        return remaining
