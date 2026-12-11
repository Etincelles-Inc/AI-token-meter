import ctypes,json,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
from token_speedometer.windows_job import spawn_subscriber

@unittest.skipUnless(os.name=='nt','Windows subscriber job lifetime')
class SubscriberJobTests(unittest.TestCase):
    def test_subscriber_runs_and_close_terminates_only_its_owned_process(self):
        process=spawn_subscriber([sys.executable,'-u','-c','import time;print("ready",flush=True);time.sleep(30)'],stdout=subprocess.PIPE,text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(),'ready')
            process._etincelles_job.close();process.wait(timeout=5)
            self.assertIsNotNone(process.returncode)
        finally:
            process._etincelles_job.close()
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close()
    def test_abrupt_owner_exit_removes_subscriber_and_descendants(self):
        code=r"""import json,subprocess,sys,time
from token_speedometer.windows_job import spawn_subscriber
worker='import os,subprocess,sys,time;child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"]);print(child.pid,flush=True);time.sleep(60)'
p=spawn_subscriber([sys.executable,'-u','-c',worker],stdout=subprocess.PIPE,text=True)
print(json.dumps({'worker':p.pid,'descendant':int(p.stdout.readline())}),flush=True)
time.sleep(60)
"""
        owner=subprocess.Popen([sys.executable,'-B','-u','-c',code],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        api=ctypes.WinDLL('kernel32');api.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];api.OpenProcess.restype=ctypes.c_void_p
        api.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];api.WaitForSingleObject.restype=ctypes.c_uint32
        api.CloseHandle.argtypes=[ctypes.c_void_p];handles=[]
        try:
            ids=json.loads(owner.stdout.readline())
            for pid in ids.values():
                handle=api.OpenProcess(0x100000,False,pid);self.assertTrue(handle);handles.append(handle)
            owner.terminate();owner.wait(timeout=5)
            for handle in handles:self.assertEqual(api.WaitForSingleObject(handle,5000),0)
        finally:
            if owner.poll() is None:owner.terminate();owner.wait(timeout=5)
            for handle in handles:api.CloseHandle(handle)
            owner.stdout.close();owner.stderr.close()
