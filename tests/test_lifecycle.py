import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from token_speedometer.auto_setup import AutomaticSetup
from token_speedometer.config import validate_config
from token_speedometer.lifecycle import PENDING, ShutdownSignal, restore_for_removal, running_copies
from token_speedometer.managed_install import OWNER, identity, settings_dir
from token_speedometer.state import EventStore

class RemovalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.home=Path(self.tmp.name).resolve()
        self.folder=self.home/'state';client=self.home/'.continue';client.mkdir()
        self.path=client/'config.yaml'
        self.original=b'models:\r\n  - name: Coder\r\n    provider: ollama\r\n    model: fixture\r\n    apiBase: http://127.0.0.1:11434 # preserve\r\n'
        self.path.write_bytes(self.original)
        self.setup=AutomaticSetup(EventStore(),home=self.home,folder=self.folder)
        self.config=validate_config({'automatic_setup':True})
        self.connection=[{'engine':'Ollama','online':True,'upstream':'http://127.0.0.1:11434'}]
        self.mock=patch('token_speedometer.proxy.CaptureProxy');self.factory=self.mock.start();self.factory.return_value.port=28630
    def tearDown(self):
        self.setup.close();self.mock.stop();self.tmp.cleanup()
    def capture(self):self.setup.tick(self.config,self.connection,10)
    def release_as_crash(self):
        self.setup._guard.close();self.setup._guard=None
        self.setup.entries=[];self.setup.shutdown.close()
    def test_cold_cleanup_recovers_capture_before_success(self):
        self.capture();self.release_as_crash()
        restore_for_removal(self.folder,home=self.home)
        self.assertEqual(self.path.read_bytes(),self.original)
        self.assertTrue((self.folder/PENDING).exists())
        self.assertEqual(json.loads((self.folder/'automatic-setup.json').read_text())['entries'],[])
    def test_cleanup_failure_preserves_app_records_and_does_not_mask_conflict(self):
        self.capture();self.release_as_crash()
        self.path.write_bytes(b'models: &advanced []\ncopy: *advanced\n')
        with self.assertRaisesRegex(RuntimeError,'need review'):restore_for_removal(self.folder,home=self.home)
        self.assertTrue(self.setup.path.exists());self.assertFalse((self.folder/PENDING).exists())
        self.assertIn(b'&advanced',self.path.read_bytes())
    def test_busy_instance_aborts_instead_of_removing_active_connections(self):
        self.capture()
        with self.assertRaisesRegex(RuntimeError,'has not released'):restore_for_removal(self.folder,home=self.home,timeout=.03)
        self.assertIn(b':28630',self.path.read_bytes());self.assertFalse((self.folder/PENDING).exists())
    def test_deleted_client_configuration_no_longer_blocks_removal(self):
        self.capture();self.release_as_crash();self.path.unlink()
        restore_for_removal(self.folder,home=self.home)
        self.assertFalse(self.path.exists())
    def test_customer_override_survives_uninstall_recovery(self):
        self.capture();self.release_as_crash()
        edited=self.path.read_bytes().replace(b':28630',b':29999');self.path.write_bytes(edited)
        restore_for_removal(self.folder,home=self.home)
        self.assertEqual(self.path.read_bytes(),edited)
    def test_removal_marker_prevents_a_late_instance_from_reconfiguring_clients(self):
        self.folder.mkdir();(self.folder/PENDING).write_text('{}')
        self.capture();self.assertTrue(self.setup.removing)
        self.assertEqual(self.path.read_bytes(),self.original)
    def test_pending_removal_restores_future_routing_and_waits_for_active_capture(self):
        self.capture()
        key=self.setup.events.store.begin('Ollama','fixture','http://127.0.0.1:11434')
        (self.folder/PENDING).write_text('{}')
        self.setup.tick(self.config,self.connection,11)
        self.assertFalse(self.setup.removing)
        self.assertEqual(self.path.read_bytes(),self.original)
        self.setup.events.store.finish(key)
        self.setup.tick(self.config,self.connection,12)
        self.assertTrue(self.setup.removing)
    def test_foreign_settings_owner_is_never_deleted_or_modified(self):
        self.folder.mkdir();(self.folder/'.owner').write_text('another-application')
        with self.assertRaisesRegex(RuntimeError,'another application'):restore_for_removal(self.folder,home=self.home)
        self.assertFalse((self.folder/PENDING).exists())
    @unittest.skipUnless(os.name=='nt','Windows cooperative lifecycle')
    def test_real_child_process_exits_and_restores_on_installer_signal(self):
        self.setup.close()
        code=r"""import sys,time
from pathlib import Path
from unittest.mock import patch
from token_speedometer.auto_setup import AutomaticSetup
from token_speedometer.state import EventStore
from token_speedometer.config import validate_config
home=Path(sys.argv[1]);setup=AutomaticSetup(EventStore(),home=home,folder=home/'state')
config=validate_config({'automatic_setup':True});connections=[{'engine':'Ollama','online':True,'upstream':'http://127.0.0.1:11434'}]
with patch('token_speedometer.proxy.CaptureProxy') as factory:
 factory.return_value.port=28630
 setup.tick(config,connections,10);print('ready',flush=True)
 while not setup.removing:
  setup.tick(config,connections,time.monotonic());time.sleep(.02)
 setup.close()
"""
        child=subprocess.Popen([sys.executable,'-B','-u','-c',code,str(self.home)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(),'ready')
            self.assertIn(b':28630',self.path.read_bytes())
            restore_for_removal(self.folder,home=self.home,timeout=5)
            stdout,stderr=child.communicate(timeout=5)
            self.assertEqual(child.returncode,0,stderr)
            self.assertEqual(self.path.read_bytes(),self.original)
        finally:
            if child.poll() is None:child.terminate();child.wait(timeout=5)
            child.stdout.close();child.stderr.close()

class InstallerIdentityTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='nt','Windows installer identity')
    def test_managed_preferences_ignore_inherited_environment_and_isolate_test_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            local=Path(tmp).resolve();install=local/'Programs/Etincelles Token Meter Test';install.mkdir(parents=True)
            (install/'distribution.json').write_text(json.dumps({'owner':OWNER,'test_only':True}))
            with patch('sys.frozen',True,create=True),patch('sys.executable',str(install/'EtincellesTokenMeter.exe')),patch('token_speedometer.windows_paths.known_folder',return_value=local):
                found=identity();self.assertTrue(found['test_only'])
                with patch.dict(os.environ,{'ETINCELLES_TOKEN_METER_HOME':str(local/'wrong')}):
                    from token_speedometer.config import data_dir
                    self.assertEqual(data_dir(),local/'Etincelles/TokenMeterTest/Settings')
            (install/'distribution.json').write_text(json.dumps({'owner':'another-app','test_only':True}))
            with patch('sys.frozen',True,create=True),patch('sys.executable',str(install/'EtincellesTokenMeter.exe')),patch('token_speedometer.windows_paths.known_folder',return_value=local):
                self.assertIsNone(identity())
    @unittest.skipUnless(os.name=='nt','Windows process identity')
    def test_process_matching_never_includes_cleanup_process_or_its_ancestors(self):
        self.assertNotIn(os.getpid(),running_copies(sys.executable))
    @unittest.skipUnless(os.name=='nt','Windows process-exit race')
    def test_process_exit_during_enumeration_is_not_a_cleanup_failure(self):
        children=[subprocess.Popen([sys.executable,'-c','import time;time.sleep(.1)']) for _ in range(8)]
        try:
            for _ in range(15):running_copies(sys.executable)
        finally:
            for child in children:child.wait(timeout=10)
    def test_shutdown_stops_new_discovery_probes(self):
        import threading
        from token_speedometer.discovery import discover
        from unittest.mock import Mock
        stop=threading.Event();stop.set();probe=Mock()
        with patch('token_speedometer.discovery.candidate_urls',return_value=['http://127.0.0.1:12345']*50):
            self.assertEqual(discover(validate_config({}),probe,stop),[])
        probe.assert_not_called()
    def test_unmanaged_program_cannot_prepare_or_remove_an_installation(self):
        from token_speedometer.lifecycle import prepare_installer_removal
        with self.assertRaisesRegex(RuntimeError,'verified per-user'):prepare_installer_removal()
