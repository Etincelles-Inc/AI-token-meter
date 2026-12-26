import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from token_speedometer.ollama_logs import LogTail,OllamaLogFeed,timing_line,shared_reader,windows_binding
from token_speedometer.state import EventStore
from token_speedometer.config import validate_config

READ=b'slot print_timing: id  0 | task 0 | prompt eval time = 68.19 ms / 6 tokens (11.36 ms per token, 87.99 tokens per second)\r\n'
WRITE=b'slot print_timing: id  0 | task 0 | eval time = 49.50 ms / 12 tokens (4.50 ms per token, 222.22 tokens per second)\r\n'

class LogTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/'server.log';self.path.write_bytes(b'')
    def tearDown(self):self.tmp.cleanup()
    def append(self,raw):
        with self.path.open('ab') as stream:stream.write(raw)
    def test_native_printed_rates_preserve_engine_first_token_accounting(self):
        self.assertEqual(timing_line(READ),('read',87.99))
        self.assertEqual(timing_line(WRITE),('write',222.22))
        self.assertNotEqual(222.22,12/.0495)
    def test_latency_and_arbitrary_text_never_become_timing(self):
        for bad in (b'[GIN] 200 | 2.4s | POST /api/generate',b'PRIVATE-PROMPT '+READ,
                    READ.replace(b'68.19 ms',b'0 ms'),READ.replace(b'/ 6 tokens',b'/ 0 tokens'),
                    WRITE.replace(b'222.22 tokens',b'inf tokens'),WRITE.replace(b'222.22 tokens',b'-1 tokens'),
                    b'x'*20000):self.assertIsNone(timing_line(bad))
    def test_initial_history_is_skipped_and_partial_lines_are_joined(self):
        self.path.write_bytes(READ);tail=LogTail(self.path);self.assertEqual(tail.read(),[])
        self.append(WRITE[:-1]);self.assertEqual(tail.read(),[])
        self.append(WRITE[-1:]);self.assertEqual(tail.read(),[('write',222.22)])
        self.assertEqual(tail.read(),[])
    def test_rotation_and_truncation_follow_new_records_without_replay(self):
        tail=LogTail(self.path);tail.read();self.append(READ);tail.read()
        self.path.rename(self.root/'server-1.log');self.path.write_bytes(WRITE)
        self.assertEqual(tail.read(),[('write',222.22)])
        self.path.write_bytes(b'');self.assertEqual(tail.read(),[])
        self.append(READ);self.assertEqual(tail.read(),[('read',87.99)])
    def test_large_backlog_drops_old_phases_and_keeps_recent_native_timing(self):
        tail=LogTail(self.path);tail.read()
        self.append(READ+b'ignored\n'*50000+WRITE)
        self.assertEqual(tail.read(),[('write',222.22)])
    def test_oversized_lines_are_discarded_without_parsing_embedded_text(self):
        tail=LogTail(self.path);tail.read();self.append(b'PRIVATE-'+b'x'*300000+READ+WRITE)
        observed=[]
        for _ in range(4):observed+=tail.read()
        self.assertEqual(observed,[('write',222.22)])
        self.assertLessEqual(len(tail.partial),16384)
    @unittest.skipUnless(os.name=='nt','Windows share-delete semantics')
    def test_reader_does_not_prevent_engine_log_rotation(self):
        with shared_reader(self.path):self.path.rename(self.root/'server-1.log')
        self.assertTrue((self.root/'server-1.log').exists())
    def test_feed_retains_only_numeric_phase_data_and_honest_model_attribution(self):
        store=EventStore();feed=OllamaLogFeed(store,self.root,resolver=lambda *_:('http://127.0.0.1:11434',123))
        feed.update([],10);self.append(b'PRIVATE-PROMPT\n'+READ+WRITE);feed.update([],11)
        value=store.sample(upstream='http://127.0.0.1:11434')
        self.assertEqual(value['read']['rate'],87.99);self.assertEqual(value['write']['rate'],222.22)
        self.assertFalse(value['read']['new']);self.assertEqual(value['read']['updated_at'],11)
        self.assertIn('not identified',value['model']);self.assertNotIn('PRIVATE-PROMPT',json.dumps(list(store.events.values())))
        self.assertIn('native runner log',value['read']['kind'])
    def test_one_output_token_clears_previous_write_and_preserves_read(self):
        store=EventStore()
        feed=OllamaLogFeed(store,self.root,resolver=lambda *_:("local",1))
        feed.update([],1)
        self.append(READ+WRITE)
        feed.update([],2)
        self.assertEqual(store.sample()["write"]["rate"],222.22)
        self.append(READ+b"slot print_timing: id 0 | task 1 | eval time = 0.00 ms / 1 tokens (0.00 ms per token, 0.00 tokens per second)\n")
        feed.update([],3)
        value=store.sample()
        self.assertEqual(value["read"]["rate"],87.99)
        self.assertEqual(value["read"]["updated_at"],3)
        self.assertIsNone(value["write"]["rate"])
        self.assertIsNone(value["write"]["updated_at"])
        self.assertFalse(value["write"]["new"])
        self.append(WRITE)
        feed.update([],4)
        self.assertEqual(store.sample()["write"]["rate"],222.22)

    def test_feed_restarts_at_eof_after_epoch_or_listener_changes(self):
        store=EventStore();binding=['http://127.0.0.1:11434',1]
        feed=OllamaLogFeed(store,self.root,resolver=lambda *_:tuple(binding));feed.update([],1)
        self.append(READ);feed.update([],2);store.clear()
        self.append(WRITE);feed.update([],3)
        self.assertIsNone(store.sample()['write']['rate'])
        self.append(READ);feed.update([],4);self.assertEqual(store.sample()['read']['rate'],87.99)
        binding[1]=2;store.clear();feed.update([],5);self.assertIsNone(store.sample()['read']['rate'])
    @unittest.skipUnless(os.name=='nt','Windows listener PID binding')
    def test_log_is_bound_to_its_verified_ollama_pid_and_matching_port(self):
        (self.root/'ollama.pid').write_text('777')
        connections=[{'engine':'Ollama','online':True,'upstream':'http://127.0.0.1:11434'},
                     {'engine':'Ollama','online':True,'upstream':'http://127.0.0.1:11435'}]
        with patch('token_speedometer.ollama_logs._process_path',return_value=Path('C:/Ollama/ollama.exe')),patch('token_speedometer.discovery.listening_addresses',return_value=[('127.0.0.1',11434,777),('127.0.0.1',11435,888)]):
            self.assertEqual(windows_binding(self.root,connections),('http://127.0.0.1:11434',777))
        with patch('token_speedometer.ollama_logs._process_path',return_value=Path('C:/other.exe')):
            self.assertIsNone(windows_binding(self.root,connections))

class MsixNoProxyTests(unittest.TestCase):
    def test_packaged_cli_never_starts_a_proxy_or_updates_capture_preferences(self):
        from token_speedometer.cli import main
        controller=Mock();controller.setup.removing=False;controller.snapshot.return_value={}
        with patch('sys.argv',['meter','--headless','--samples','1']),patch('token_speedometer.cli.load_config',return_value=validate_config({})),patch('token_speedometer.cli.Controller',return_value=controller),patch('token_speedometer.cli.CaptureProxy') as proxy,patch('token_speedometer.cli.save_config') as save,patch('token_speedometer.package_identity.is_store_install',return_value=True),patch('token_speedometer.cli.time.sleep'),patch('builtins.print'):
            main()
        proxy.assert_not_called();save.assert_not_called();controller.start.assert_called_once();controller.close.assert_called_once()
    def test_native_test_identity_cannot_be_used_for_store_submission(self):
        from tools.build_store import manifest,NATIVE_TEST_IDENTITY
        with self.assertRaises(ValueError):manifest(NATIVE_TEST_IDENTITY,'0.6.0.0')
        self.assertIn(b'NativeTest',manifest(NATIVE_TEST_IDENTITY,'0.6.0.0',True))

    @unittest.skipUnless(os.name=='nt','Windows MSIX edition boundary')
    def test_unregistered_msix_payload_fails_closed_and_cannot_use_external_home(self):
        from token_speedometer.package_identity import is_store_install
        from token_speedometer.config import data_dir
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'msix-native-only.json').write_text('{}')
            with patch('sys.frozen',True,create=True),patch('sys.executable',str(root/'EtincellesTokenMeter.exe')),patch('token_speedometer.package_identity.package_family',return_value=None),patch('token_speedometer.config.package_family',return_value=None),patch.dict(os.environ,{'ETINCELLES_TOKEN_METER_HOME':str(root/'outside')}):
                self.assertTrue(is_store_install())
                with self.assertRaisesRegex(RuntimeError,'installed Windows package'):data_dir()
                self.assertFalse((root/'outside').exists())

    def test_msix_disable_and_recovery_never_touch_external_settings_or_create_global_locks(self):
        from token_speedometer.auto_setup import AutomaticSetup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);setup=AutomaticSetup(EventStore(),home=root,folder=root/'state')
            setup.entries=[{'path':str(root/'outside'),'after':'http://127.0.0.1:12345'}]
            with patch('token_speedometer.package_identity.is_store_install',return_value=True),patch.object(setup,'_claim') as claim,patch.object(setup.shortcuts,'proposals') as proposals:
                setup.recover();setup.restore_all();setup.enable_metrics();setup.close()
                claim.assert_not_called();proposals.assert_not_called()
            self.assertFalse((root/'.integration-lock').exists())
            self.assertFalse((root/'state').exists())
