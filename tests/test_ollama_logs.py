import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from token_speedometer.ollama_logs import LogTail,OllamaLogFeed,timing_line,shared_reader,windows_binding,running_model,NO_RESIDENT,LOOKUP_TIMEOUT
from token_speedometer.session import SessionHistory
from token_speedometer.state import EventStore
from token_speedometer.config import validate_config

READ=b'slot print_timing: id  0 | task 0 | prompt eval time = 68.19 ms / 6 tokens (11.36 ms per token, 87.99 tokens per second)\r\n'
WRITE=b'slot print_timing: id  0 | task 0 | eval time = 49.50 ms / 12 tokens (4.50 ms per token, 222.22 tokens per second)\r\n'
LOCAL='http://127.0.0.1:11434'
LIVE=b'slot print_timing: id  0 | task 0 | n_gen =    405, tg =   1.94 t/s, tg_3s =   2.24 t/s\r\n'
START=b'slot launch_slot_: id  0 | task 0 | processing task, is_child = 0\n'

class ModelLookupTests(unittest.TestCase):
    def test_read_only_running_models_not_catalogue(self):
        for address,base in ((LOCAL,LOCAL),('http://localhost:11434/',LOCAL),
                             ('http://[::1]:9876','http://[::1]:9876')):
            with patch('token_speedometer.ollama_logs.fetch',return_value='{"models":[{"name":"qwen:7b"}]}') as get:
                self.assertEqual(running_model(address),'qwen:7b')
                get.assert_called_once_with(base+'/api/ps',{'_discovery':True},timeout=.5)

    def test_untrusted_addresses_cannot_trigger_model_lookups(self):
        with patch('token_speedometer.ollama_logs.fetch') as get:
            for base in ('http://example.org','http://user:secret@localhost','http://@localhost',
                         LOCAL+'?key=secret',LOCAL+'#abc',LOCAL+'/override','http://localhost:0',
                         'https://localhost','http://[::','http://localhost:99999'):
                self.assertIsNone(running_model(base))
            get.assert_not_called()

    def test_ambiguous_missing_and_malformed_metadata_never_choose_a_model(self):
        with patch('token_speedometer.ollama_logs.fetch') as get:
            get.return_value=json.dumps({'models':[{'name':'A','expires_at':'later'},{'name':'B'}]})
            self.assertEqual(running_model(LOCAL),'')
            get.return_value='{"models":[]}'
            self.assertIs(running_model(LOCAL),NO_RESIDENT)
            for rows in ([None],[{}],[{'name':'A','model':'B'}],[{'name':43}],
                         [{'name':' '}],[{'model':'A\nB'}],[{'model':'z'*1025}]):
                get.return_value=json.dumps({'models':rows})
                self.assertIsNone(running_model(LOCAL))
            for bad in ('null','{','[]','{"models":"bad"}'):
                get.return_value=bad
                self.assertIsNone(running_model(LOCAL))
            get.return_value='{"models":[{"model":"only:latest"}]}'
            self.assertEqual(running_model(LOCAL),'only:latest')
            get.side_effect=TimeoutError
            self.assertIs(running_model(LOCAL),LOOKUP_TIMEOUT)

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
    def test_live_write_is_the_latest_native_interval_and_ignores_noise(self):
        self.assertEqual(timing_line(LIVE),('live_write',2.24))
        for bad in (LIVE.replace(b'405',b'1'),LIVE.replace(b'2.24',b'0.00'),LIVE.replace(b'1.94',b'inf'),
                    LIVE.replace(b'2.24',b'-2'),LIVE.replace(b'2.24',b'9'*400),b'text '+LIVE,
                    LIVE.replace(b'tg_3s',b'other'),LIVE.rstrip()+b' trailing text'):
            self.assertIsNone(timing_line(bad))
    def test_live_samples_do_not_weight_completed_model_history(self):
        history=SessionHistory();store=EventStore(history)
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),Mock(side_effect=['A','A','B','A','A']))
        feed.update([],1)
        for stamp,lines,expected in ((2,READ+WRITE,(222.22,)),(3,LIVE,(222.22,)),(4,START+LIVE,()),(5,START+LIVE,(222.22,))):
            self.append(lines);feed.update([],stamp)
            value=store.sample();history.observe(value,{})
            self.assertEqual(history.snapshot('peak')['write']['rates'],expected)
            if stamp>2:
                self.assertEqual(value['write']['rate'],2.24)
                self.assertTrue(value['capabilities']['live_write'])
                self.assertIsNone(value['read']['rate'])
                self.assertEqual(value['write']['requests'],0)
        self.append(LIVE+READ+WRITE.replace(b'222.22',b'111.11'));feed.update([],6)
        value=store.sample();history.observe(value,{})
        self.assertFalse(value['capabilities']['live_write'])
        self.assertEqual(history.snapshot('peak')['write']['rates'],(222.22,111.11))
        self.assertAlmostEqual(history.snapshot('average')['write']['summary'],166.665)
        self.assertEqual(history.snapshot('average')['read']['rates'],(87.99,87.99))
    def test_keepalive_zero_matches_only_the_task_with_live_evidence(self):
        history=SessionHistory();store=EventStore(history)
        lookup=Mock(side_effect=['A',NO_RESIDENT,NO_RESIDENT,NO_RESIDENT])
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lookup)
        feed.update([],1)
        self.append(LIVE);feed.update([],2)
        self.assertFalse(history.sources)
        self.append(READ);feed.update([],4)
        self.append(WRITE);feed.update([],5)
        value=store.sample();history.observe(value,{})
        self.assertEqual(value['model'],'A')
        self.assertEqual(value['model_attribution'],'live_task')
        self.assertEqual(history.snapshot('peak')['read']['rates'],(87.99,))
        self.assertEqual(history.snapshot('average')['write']['rates'],(222.22,))
        self.append(READ+WRITE);feed.update([],6)
        self.assertEqual(store.sample()['model_attribution'],'unconfirmed')
        self.assertEqual(history.snapshot('peak')['read']['count'],1)
    def test_unload_never_guesses_after_a_switch_ambiguity_or_invalid_metadata(self):
        marker=b'time=2026-01-01T12:00:00Z level=INFO source=sched.go:803 msg="loaded runners" count=1\n'
        for final,lines,stamp in ((None,WRITE,3),('',WRITE,3),(NO_RESIDENT,WRITE,20),
                                  (NO_RESIDENT,WRITE.replace(b'task 0',b'task 1'),3),
                                  (NO_RESIDENT,WRITE.replace(b'id  0',b'id  1'),3),
                                  (NO_RESIDENT,marker+READ+WRITE,3),(LOOKUP_TIMEOUT,START+READ+WRITE,3),
                                  (LOOKUP_TIMEOUT,marker+WRITE,3),('different',READ+WRITE,3)):
            history=SessionHistory();store=EventStore(history)
            feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),Mock(side_effect=['A',final]))
            feed.update([],1)
            self.append(LIVE);feed.update([],2)
            self.append(lines);feed.update([],stamp)
            self.assertEqual(store.sample()['model_attribution'],'unconfirmed')
            self.assertFalse(history.sources)
    def test_final_model_lookup_timeout_during_immediate_unload(self):
        for before in (START,LIVE,START+LIVE):
            history=SessionHistory();store=EventStore(history)
            feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123))
            with patch('token_speedometer.ollama_logs.fetch',side_effect=['{"models":[{"name":"qwen:72b"}]}',TimeoutError()]):
                feed.update([],1)
                self.append(before);feed.update([],2)
                self.assertEqual(store.sample()['model'],'qwen:72b')
                self.assertFalse(history.sources)
                self.append(READ+WRITE);feed.update([],4)
            event=store.sample();history.observe(event,{})
            self.assertEqual(event['model_attribution'],'live_task')
            self.assertEqual(event['model'],'qwen:72b')
            self.assertEqual(history.snapshot('peak')['read']['rates'],(87.99,))
            self.assertEqual(history.snapshot('average')['write']['rates'],(222.22,))
    def test_slow_prefill_then_first_live_rate_arrives_during_unload(self):
        history=SessionHistory();store=EventStore(history)
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),
                           Mock(side_effect=['A',LOOKUP_TIMEOUT,NO_RESIDENT]))
        feed.update([],1)
        self.append(START);feed.update([],2)
        self.append(LIVE);feed.update([],27)
        self.assertEqual(store.sample()['model'],'A')
        self.assertTrue(store.sample()['write']['live'])
        self.assertFalse(history.sources)
        self.append(READ+WRITE);feed.update([],28)
        history.observe(store.sample(),{})
        self.assertEqual(store.sample()['model'],'A')
        self.assertEqual(history.snapshot('average')['write']['rates'],(222.22,))
    def test_ambiguous_task_does_not_transfer_to_the_remaining_model_on_unload(self):
        for first in (START, LIVE):
            history=SessionHistory();store=EventStore(history)
            feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),
                               Mock(side_effect=['A','','B','B']))
            feed.update([],1)
            self.append(READ+WRITE);feed.update([],2)
            self.append(first);feed.update([],3)
            self.assertEqual(store.sample()['model'],'Multiple models loaded')
            self.assertEqual(store.sample()['model_attribution'],'unconfirmed')
            self.append(READ+WRITE);feed.update([],4)
            value=store.sample();history.observe(value,{})
            self.assertEqual(value['model_attribution'],'unconfirmed')
            self.assertEqual(value['write']['rate'],222.22)
            self.assertIsNone(history.snapshot('peak')['write']['summary'])
            self.assertEqual(len(history.sources),1)
            self.append(START+READ+WRITE);feed.update([],5)
            self.assertEqual(store.sample()['model'],'B')
            self.assertEqual(len(history.sources),2)
    def test_task_id_reuse_after_expired_start_is_not_an_unload_match(self):
        store=EventStore()
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),Mock(side_effect=['A',NO_RESIDENT]))
        feed.update([],1)
        self.append(START);feed.update([],2)
        self.append(READ+WRITE);feed.update([],123)
        self.assertEqual(store.sample()['model_attribution'],'unconfirmed')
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
        store=EventStore();feed=OllamaLogFeed(store,self.root,resolver=lambda *_:(LOCAL,123),model_lookup=lambda _:None)
        feed.update([],10);self.append(b'PRIVATE-PROMPT\n'+READ+WRITE);feed.update([],11)
        value=store.sample(upstream='http://127.0.0.1:11434')
        self.assertEqual(value['read']['rate'],87.99);self.assertEqual(value['write']['rate'],222.22)
        self.assertFalse(value['read']['new']);self.assertEqual(value['read']['updated_at'],11)
        self.assertEqual(value['model_attribution'],'unconfirmed')
        self.assertNotIn('PRIVATE-PROMPT',json.dumps(list(store.events.values())))
        self.assertIn('native runner log',value['read']['kind'])

    def test_switch_back_restores_independent_histories_and_no_stale_phase(self):
        history=SessionHistory();store=EventStore(history)
        lookup=Mock(side_effect=['A','B','A','B'])
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lookup)
        feed.update([],1);feed.update([],2)
        lookup.assert_not_called()
        def update(stamp,lines,model):
            self.append(lines);feed.update([],stamp)
            value=store.sample(upstream=LOCAL)
            self.assertEqual(value['model'],model)
            self.assertEqual(value['model_attribution'],'sole_loaded')
            history.observe(value,{'backend':'ollama'})
            return value
        update(3,READ+WRITE,'A')
        b=update(4,WRITE.replace(b'222.22',b'51.25'),'B')
        self.assertIsNone(b['read']['rate'])
        self.assertIsNone(b['read']['updated_at'])
        self.assertEqual(history.snapshot('peak')['write']['rates'],(51.25,))
        a=update(5,READ.replace(b'87.99',b'90.01'),'A')
        self.assertIsNone(a['write']['rate'])
        self.assertEqual(history.snapshot('peak')['read']['rates'],(87.99,90.01))
        self.assertEqual(history.snapshot('average')['read']['summary'],89.0)
        self.assertEqual(history.snapshot('peak')['write']['summary'],222.22)
        update(6,READ+WRITE.replace(b'222.22',b'31.25'),'B')
        self.assertEqual(history.snapshot('peak')['write']['summary'],51.25)
        self.assertEqual(history.snapshot('average')['write']['summary'],41.25)
        self.assertEqual(lookup.call_count,4)

    def test_multiple_or_unavailable_models_pause_history_and_recover_without_relabelling(self):
        history=SessionHistory();store=EventStore(history)
        lookup=Mock(side_effect=['A','',None,'A'])
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lookup)
        feed.update([],1)
        for stamp in range(2,6):
            self.append(READ+WRITE.replace(b'222.22',str(stamp).encode()))
            feed.update([],stamp)
            value=store.sample();history.observe(value,{})
            self.assertEqual(value['write']['rate'],stamp)
            if stamp in (3,4):
                self.assertEqual(value['model_attribution'],'unconfirmed')
                self.assertIn('paused',value['message'])
                self.assertEqual(history.snapshot('peak')['write']['rates'],())
                self.assertEqual(store.sample('A')['write']['rate'],2)
        self.assertEqual(history.snapshot('average')['write']['rates'],(2,5))
        self.assertEqual(len(history.sources),1)

    def test_runner_switch_inside_poll_never_labels_earlier_timing_as_next_model(self):
        history=SessionHistory();store=EventStore(history)
        lookup=Mock(return_value='B')
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lookup)
        feed.update([],1)
        marker=b'time=2026-01-01T12:00:00Z level=INFO source=sched.go:803 msg="loaded runners" count=1\n'
        self.append(READ+WRITE+marker)
        feed.update([],2)
        self.assertEqual(store.sample()['model_attribution'],'unconfirmed')
        self.assertFalse(history.sources)
        lookup.assert_not_called()
        self.append(READ+WRITE+marker+WRITE.replace(b'222.22',b'44.0'));feed.update([],3)
        value=store.sample();history.observe(value,{})
        self.assertEqual(value['model'],'B')
        self.assertIsNone(value['read']['rate'])
        self.assertEqual(history.snapshot('peak')['write']['rates'],(44,))

    def test_ambiguous_to_identified_discards_unassigned_phases(self):
        history=SessionHistory();store=EventStore(history)
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),Mock(side_effect=['A','','B']))
        feed.update([],1)
        self.append(READ+WRITE);feed.update([],2)
        self.append(READ);feed.update([],3)
        self.assertIsNone(store.sample()['write']['rate'])
        self.append(WRITE);feed.update([],4)
        self.assertIsNone(store.sample()['read']['rate'])
        self.assertEqual(store.sample()['model'],'B')

    def test_single_model_changes_do_not_relabel_previous_completion_on_idle(self):
        store=EventStore()
        lookup=Mock(return_value='A')
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lookup)
        feed.update([],1)
        self.append(READ+WRITE);feed.update([],2)
        lookup.return_value='B'
        feed.update([],3)
        self.assertEqual(store.sample()['model'],'A')
        lookup.assert_called_once_with(LOCAL)
        self.assertIn('inferred',feed.report())

    def test_two_completed_requests_in_one_poll_count_once_each(self):
        history=SessionHistory();store=EventStore(history)
        feed=OllamaLogFeed(store,self.root,lambda *_:(LOCAL,123),lambda _:'A')
        feed.update([],1)
        self.append(READ+WRITE+READ+WRITE.replace(b'222.22',b'111.11'))
        feed.update([],2)
        for _ in range(3):history.observe(store.sample(),{})
        self.assertEqual(history.snapshot('peak')['read']['rates'],(87.99,87.99))
        self.assertEqual(history.snapshot('peak')['write']['rates'],(222.22,111.11))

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
        feed=OllamaLogFeed(store,self.root,resolver=lambda *_:tuple(binding),model_lookup=lambda _:'A');feed.update([],1)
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
            for base in ('http://[::1]:11434',LOCAL+'/api',LOCAL+'?a=b','http://bad@localhost:11434',
                         'http://127.0.0.1:99999'):
                self.assertIsNone(windows_binding(self.root,[dict(connections[0],upstream=base)]))
        with patch('token_speedometer.ollama_logs._process_path',return_value=Path('C:/other.exe')):
            self.assertIsNone(windows_binding(self.root,connections))

class MsixNoProxyTests(unittest.TestCase):
    def test_loaded_model_lookup_requires_approval_verified_binding_and_new_timings(self):
        from token_speedometer.auto_setup import AutomaticSetup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);store=EventStore()
            setup=AutomaticSetup(store,home=root,folder=root/'state',lifecycle=False)
            feed=setup.ollama_logs;feed.folder.mkdir()
            log=feed.folder/'server.log';log.write_bytes(READ+WRITE)
            feed.resolver=Mock(return_value=None);feed.model_lookup=Mock(return_value='A')
            enabled={'automatic_setup':True}
            with patch('token_speedometer.package_identity.is_store_install',return_value=True):
                for choice in (None,False):setup.tick({'automatic_setup':choice},[],1)
                feed.resolver.assert_not_called()
                setup.tick(enabled,[],2)
                self.assertIsNone(feed.tail)
                feed.resolver.return_value=(LOCAL,123)
                setup.tick(enabled,[],3)
                feed.model_lookup.assert_not_called()
                with log.open('ab') as f:f.write(READ+WRITE)
                setup.tick(enabled,[],4);setup.tick(enabled,[],5)
                self.assertEqual(store.sample()['model'],'A')
                setup.tick({'automatic_setup':False},[],6)
                with log.open('ab') as f:f.write(WRITE)
                setup.tick({'automatic_setup':False},[],7);setup.tick(enabled,[],8)
                feed.model_lookup.assert_called_once_with(LOCAL)
                setup.close()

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
