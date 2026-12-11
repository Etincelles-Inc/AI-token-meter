"""Lifetime-bound native statistics subscribers; never attach existing engine processes."""
import ctypes
import os
import subprocess

class OwnedJob:
    def __init__(self):
        from ctypes import wintypes as w
        class Limits(ctypes.Structure):
            _fields_=[('process_time',ctypes.c_int64),('job_time',ctypes.c_int64),('flags',w.DWORD),
                      ('min_working',ctypes.c_size_t),('max_working',ctypes.c_size_t),('active',w.DWORD),
                      ('affinity',ctypes.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
        class IO(ctypes.Structure):
            _fields_=[(name,ctypes.c_uint64) for name in ('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]
        class Extended(ctypes.Structure):
            _fields_=[('limits',Limits),('io',IO),('process_memory',ctypes.c_size_t),('job_memory',ctypes.c_size_t),
                      ('peak_process',ctypes.c_size_t),('peak_job',ctypes.c_size_t)]
        self.api=ctypes.WinDLL('kernel32',use_last_error=True)
        self.api.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];self.api.CreateJobObjectW.restype=w.HANDLE
        self.api.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
        self.api.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
        self.api.CloseHandle.argtypes=[w.HANDLE]
        self.handle=self.api.CreateJobObjectW(None,None)
        if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
        limits=Extended();limits.limits.flags=0x2000 # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.api.SetInformationJobObject(self.handle,9,ctypes.byref(limits),ctypes.sizeof(limits)):
            error=ctypes.get_last_error();self.close();raise ctypes.WinError(error)
    def assign(self,process):
        if not self.api.AssignProcessToJobObject(self.handle,int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())
    def close(self):
        if self.handle:self.api.CloseHandle(self.handle);self.handle=None

def _resume_owned_process(pid):
    from ctypes import wintypes as w
    class Entry(ctypes.Structure):
        _fields_=[('size',w.DWORD),('usage',w.DWORD),('tid',w.DWORD),('pid',w.DWORD),
                  ('priority',w.LONG),('delta',w.LONG),('flags',w.DWORD)]
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];api.CreateToolhelp32Snapshot.restype=w.HANDLE
    api.Thread32First.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];api.Thread32Next.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]
    api.OpenThread.argtypes=[w.DWORD,w.BOOL,w.DWORD];api.OpenThread.restype=w.HANDLE
    api.ResumeThread.argtypes=[w.HANDLE];api.ResumeThread.restype=w.DWORD;api.CloseHandle.argtypes=[w.HANDLE]
    snapshot=api.CreateToolhelp32Snapshot(4,0)
    if snapshot==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    entry=Entry();entry.size=ctypes.sizeof(entry);resumed=False
    try:
        more=api.Thread32First(snapshot,ctypes.byref(entry))
        while more:
            if entry.pid==pid:
                thread=api.OpenThread(2,False,entry.tid)
                if not thread:raise ctypes.WinError(ctypes.get_last_error())
                try:
                    if api.ResumeThread(thread)==0xffffffff:raise ctypes.WinError(ctypes.get_last_error())
                    resumed=True
                finally:api.CloseHandle(thread)
            more=api.Thread32Next(snapshot,ctypes.byref(entry))
    finally:api.CloseHandle(snapshot)
    if not resumed:raise OSError('The owned statistics subscriber could not start safely.')

def spawn_subscriber(args,**kwargs):
    if os.name!='nt':return subprocess.Popen(args,**kwargs)
    job=OwnedJob();process=None
    try:
        # Assign before any subscriber code runs, so its children cannot escape the job.
        kwargs['creationflags']=kwargs.get('creationflags',0)|4 # CREATE_SUSPENDED
        process=subprocess.Popen(args,**kwargs)
        job.assign(process);process._etincelles_job=job
        _resume_owned_process(process.pid)
        return process
    except Exception:
        job.close()
        if process is not None:
            if process.poll() is None:process.kill()
            process.wait(timeout=5)
            if process.stdout:process.stdout.close()
        raise
