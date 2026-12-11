"""Cooperative installer removal. Never terminates inference engines or other apps."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys
import time

PENDING = "removal-pending.json"

class ShutdownSignal:
    def __init__(self, folder, create=True):
        self.handle = None
        if os.name != "nt":
            return
        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        self.api.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        self.api.CreateEventW.restype = ctypes.c_void_p
        self.api.OpenEventW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
        self.api.OpenEventW.restype = ctypes.c_void_p
        self.api.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.api.WaitForSingleObject.restype = ctypes.c_uint32
        self.api.SetEvent.argtypes = [ctypes.c_void_p]
        self.api.CloseHandle.argtypes = [ctypes.c_void_p]
        key = hashlib.sha256(os.path.normcase(str(Path(folder).resolve())).encode()).hexdigest()
        name = "Local\\Etincelles.TokenMeter.Shutdown." + key
        self.handle = self.api.CreateEventW(None, True, False, name) if create else self.api.OpenEventW(0x100002, False, name)
        if create and not self.handle:
            raise OSError("Cannot establish the meter's removal coordination.")
    def requested(self):
        return bool(self.handle and self.api.WaitForSingleObject(self.handle, 0) == 0)
    def request(self):
        if self.handle and not self.api.SetEvent(self.handle):
            raise OSError("Cannot notify the running meter.")
    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None

def running_copies(executable):
    """Exact executable paths only; exclude this cleanup process and its launcher."""
    if os.name != "nt":
        return []
    from ctypes import wintypes as w
    class Entry(ctypes.Structure):
        _fields_ = [("size",w.DWORD),("usage",w.DWORD),("pid",w.DWORD),("heap",ctypes.c_size_t),
                    ("module",w.DWORD),("threads",w.DWORD),("parent",w.DWORD),("priority",w.LONG),
                    ("flags",w.DWORD),("exe",w.WCHAR*260)]
    api=ctypes.WinDLL("kernel32",use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];api.CreateToolhelp32Snapshot.restype=w.HANDLE
    api.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]
    api.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]
    api.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];api.OpenProcess.restype=w.HANDLE
    api.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
    api.CloseHandle.argtypes=[w.HANDLE]
    api.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];api.WaitForSingleObject.restype=w.DWORD
    snapshot=api.CreateToolhelp32Snapshot(2,0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise OSError("Cannot verify running meter instances.")
    rows=[];entry=Entry();entry.size=ctypes.sizeof(entry)
    try:
        more=api.Process32FirstW(snapshot,ctypes.byref(entry))
        while more:
            rows.append((entry.pid,entry.parent,entry.exe))
            more=api.Process32NextW(snapshot,ctypes.byref(entry))
    finally:api.CloseHandle(snapshot)
    parents={p:parent for p,parent,_ in rows};skip={os.getpid()};current=os.getpid()
    while current in parents and parents[current] not in skip:
        current=parents[current];skip.add(current)
    wanted=os.path.normcase(str(Path(executable).resolve()));result=[]
    for pid,_,name in rows:
        if pid in skip or name.lower()!=Path(executable).name.lower():continue
        handle=api.OpenProcess(0x101000,False,pid)
        if not handle:continue
        try:
            length=w.DWORD(32768);buffer=ctypes.create_unicode_buffer(length.value)
            if not api.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(length)):
                # A process can exit between the snapshot, OpenProcess and this query.
                if api.WaitForSingleObject(handle,0)==0:continue
                # A terminating process can lose its image path before its handle signals.
                # Conservatively wait/retry this possible match; never terminate it.
                result.append(pid);continue
            if os.path.normcase(str(Path(buffer.value).resolve()))==wanted:result.append(pid)
        finally:api.CloseHandle(handle)
    return result

def restore_for_removal(folder, home=None, timeout=35):
    """Return success only after owned integrations restore and the setup lock is free."""
    from .auto_setup import AutomaticSetup, atomic
    from .state import EventStore
    from .config import OWNER
    folder=Path(folder)
    if folder.is_symlink() or folder.resolve()!=folder.absolute():raise RuntimeError("The settings location is redirected; removal stopped.")
    folder.mkdir(parents=True,exist_ok=True)
    owner=folder/".owner"
    if owner.exists() and (owner.is_symlink() or owner.read_text().strip()!=OWNER):
        raise RuntimeError("The settings location belongs to another application.")
    pending=folder/PENDING
    if pending.is_symlink():raise RuntimeError("The removal record is redirected.")
    atomic(pending,json.dumps({"owner":"etincelles-meter-removal-v1"}).encode())
    signal=ShutdownSignal(folder,create=False)
    deadline=time.monotonic()+timeout
    success=False
    try:
        signal.request()
        while True:
            setup=AutomaticSetup(EventStore(),home=home,folder=folder,lifecycle=False)
            try:
                if setup._claim():
                    setup.restore_all()
                    if setup.entries or setup.shortcut_entries:
                        raise RuntimeError("AI settings need review. The app was kept installed; no independent edits were overwritten.")
                    success=True
                    return
            finally:setup.close()
            if time.monotonic()>=deadline:
                raise RuntimeError("A running meter has not released its AI connections. Removal stopped.")
            time.sleep(.1)
    finally:
        signal.close()
        if not success and pending.exists() and not pending.is_symlink():pending.unlink()

def prepare_installer_removal(updating=False):
    from .managed_install import identity, settings_dir, integration_home, shortcut_path
    from .install import shortcut_owned
    info=identity()
    if info is None:raise RuntimeError("This command is only available to the verified per-user installer.")
    folder=settings_dir(info)
    try:
        restore_for_removal(folder,home=integration_home(info))
        deadline=time.monotonic()+30
        while running_copies(sys.executable):
            if time.monotonic()>=deadline:raise RuntimeError("A running meter has not closed. Removal stopped.")
            time.sleep(.1)
        if not updating:
            path=shortcut_path(info)
            if path.exists() and shortcut_owned(path,info["root"]):path.unlink()
            # Remove exact owned settings only after successful restoration. Unknown files survive.
            from .config import OWNER
            owner=folder/".owner"
            if owner.is_file() and not owner.is_symlink() and owner.read_text().strip()==OWNER:
                for name in ("config.json","config.tmp","automatic-setup.json","removal-error.json",".owner"):
                    path=folder/name
                    if path.is_file() and not path.is_symlink():path.unlink()
    except Exception as exc:
        from .auto_setup import atomic
        # Only fixed lifecycle messages are retained, never request/response text or keys.
        message=str(exc) if isinstance(exc,RuntimeError) else "Restoration could not finish safely; the app was kept installed."
        if folder.is_dir() and folder.resolve()==folder.absolute():
            atomic(folder/"removal-error.json",json.dumps({"owner":"etincelles-meter-removal-v1","message":message,"error_type":type(exc).__name__,"winerror":getattr(exc,"winerror",None)}).encode())
            (folder/PENDING).unlink(missing_ok=True)
        raise
