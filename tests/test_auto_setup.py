import json,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from token_speedometer.auto_setup import AutomaticSetup,continue_fields
from token_speedometer.config import validate_config
from token_speedometer.state import EventStore
from token_speedometer.lmstudio_events import StudioEvents,event_timing
from token_speedometer.metrics_setup import MetricsShortcuts,sha

class CaptureSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);folder=self.root/".continue";folder.mkdir()
        self.path=folder/"config.yaml"
        self.original=b'# Preserve comments and CRLF\r\nname: Local\r\nversion: 1.0.0\r\nschema: v1\r\nmodels:\r\n  - name: Coder\r\n    provider: ollama\r\n    model: test-model\r\n    apiBase: \'http://127.0.0.1:11434\' # preserve\r\n    apiKey: NEVER-COPY-THIS\r\n'
        self.path.write_bytes(self.original)
        self.store=EventStore();self.setup=AutomaticSetup(self.store,home=self.root,folder=self.root/"state")
        self.config=validate_config({"automatic_setup":True,"proxy_port":28630})
        self.connections=[{"engine":"Ollama","upstream":"http://127.0.0.1:11434","online":True}]
        self.store_patch=patch("token_speedometer.package_identity.is_store_install",return_value=False);self.store_patch.start()
        self.proxy_patch=patch("token_speedometer.proxy.CaptureProxy")
        factory=self.proxy_patch.start();factory.return_value.port=28630
    def tearDown(self):self.setup.close();self.proxy_patch.stop();self.store_patch.stop();self.tmp.cleanup()
    def test_no_configuration_changes_without_consent(self):
        self.setup.tick({**self.config,"automatic_setup":None},self.connections,10)
        self.assertEqual(self.path.read_bytes(),self.original)
    def test_exact_connection_edits_and_normal_close_restore_all_other_bytes(self):
        self.setup.tick(self.config,self.connections,10)
        expected=self.original.replace(b"'http://127.0.0.1:11434'",b'"http://127.0.0.1:28630"')
        self.assertEqual(self.path.read_bytes(),expected)
        self.assertNotIn("NEVER-COPY-THIS",self.setup.path.read_text())
        self.setup.close();self.assertEqual(self.path.read_bytes(),self.original)
    def test_disabling_restores_the_connection(self):
        self.setup.tick(self.config,self.connections,10)
        self.setup.tick({**self.config,"automatic_setup":False},self.connections,11)
        self.assertEqual(self.path.read_bytes(),self.original)
    def test_unrelated_customer_changes_survive_restoration(self):
        self.setup.tick(self.config,self.connections,10)
        raw=self.path.read_bytes().replace(b'NEVER-COPY-THIS',b'NEW-CUSTOMER-KEY');self.path.write_bytes(raw)
        self.setup.close();self.assertEqual(self.path.read_bytes(),self.original.replace(b'NEVER-COPY-THIS',b'NEW-CUSTOMER-KEY'))
    def test_customer_url_override_is_never_overwritten(self):
        self.setup.tick(self.config,self.connections,10)
        self.path.write_bytes(self.path.read_bytes().replace(b':28630',b':29999'))
        self.setup.close();self.assertIn(b':29999',self.path.read_bytes());self.assertEqual(len(self.setup.entries),0)
    def test_model_reordering_uses_identity_instead_of_list_position(self):
        self.setup.tick(self.config,self.connections,10)
        raw=self.path.read_bytes();start=raw.index(b'  - name: Coder')
        self.path.write_bytes(raw[:start]+b'  - name: Other\r\n    provider: openai\r\n    model: other\r\n'+raw[start:])
        self.setup.close();self.assertIn(b"'http://127.0.0.1:11434'",self.path.read_bytes())
        self.assertIn(b'  - name: Other',self.path.read_bytes())
    def test_recovery_after_interruption_restores_original_url(self):
        self.setup.tick(self.config,self.connections,10)
        # Emulate OS process teardown releasing the lock, before the cleanup handler ran.
        self.setup._guard.close();self.setup._guard=None
        recovered=AutomaticSetup(self.store,home=self.root,folder=self.root/"state")
        recovered.recover();self.assertEqual(self.path.read_bytes(),self.original);recovered.close();self.setup.entries=[]
    def test_store_edition_never_mutates_external_client_or_startup_settings(self):
        with patch("token_speedometer.package_identity.is_store_install",return_value=True),patch.object(self.setup,"enable_metrics") as metrics:
            self.setup.tick(self.config,self.connections,10)
        self.assertEqual(self.path.read_bytes(),self.original);metrics.assert_not_called()
    def test_competing_meter_cannot_restore_or_replace_a_live_integration(self):
        self.setup.tick(self.config,self.connections,10)
        other=AutomaticSetup(self.store,home=self.root,folder=self.root/"state")
        other.recover();self.assertIn(b':28630',self.path.read_bytes());other.entries=[];other.close()
    def test_ambiguous_or_advanced_yaml_stays_unchanged(self):
        for raw in (b'models: []\nmodels: []\n',b'models: &x []\nmore: *x\n'):
            with self.assertRaises(ValueError):continue_fields(raw)
    def test_default_ollama_url_is_inserted_and_removed_without_other_edits(self):
        for final_newline in (b"",b"\r\n"):
            original=b'models:\r\n  - name: Coder\r\n    model: local\r\n    provider: ollama'+final_newline
            self.path.write_bytes(original);self.setup.next_scan=0
            self.setup.tick(self.config,self.connections,10)
            self.assertIn(b'apiBase: "http://127.0.0.1:28630"',self.path.read_bytes())
            self.setup.recover();self.assertEqual(self.path.read_bytes(),original)

    def test_distinct_engines_get_distinct_capture_connections_without_route_guessing(self):
        self.path.write_text('models:\n  - name: A\n    provider: ollama\n    model: shared\n    apiBase: http://localhost:11434\n  - name: B\n    provider: ollama\n    model: shared\n    apiBase: http://127.0.0.1:11500\n')
        original=self.path.read_bytes()
        ports=iter((28631,28632))
        from token_speedometer.proxy import CaptureProxy
        factory=CaptureProxy
        def create(*args):
            proxy=Mock();proxy.port=next(ports);return proxy
        factory.side_effect=create
        connections=self.connections+[{'engine':'Ollama','upstream':'http://127.0.0.1:11500','online':True}]
        self.setup.tick(self.config,connections,10)
        self.assertIn(b':28631',self.path.read_bytes());self.assertIn(b':28632',self.path.read_bytes())
        targets=[call.args[0]() for call in factory.call_args_list]
        self.assertEqual([t['upstream'] for t in targets],['http://localhost:11434','http://127.0.0.1:11500'])
        self.assertEqual(targets[0]['_timing_source'],'http://127.0.0.1:11434')
        self.setup.close();self.assertEqual(self.path.read_bytes(),original)

    def test_json_configuration_keeps_formatting(self):
        self.path.unlink();self.path=self.path.with_suffix('.json')
        original=b'{ "models": [{ "title": "Coder", "provider": "ollama", "model": "x", "apiBase": "http://localhost:11434" }] }\n'
        self.path.write_bytes(original);self.setup.tick(self.config,self.connections,10)
        self.assertIn(b':28630',self.path.read_bytes());self.setup.close();self.assertEqual(self.path.read_bytes(),original)

class DisabledMetricsTests(unittest.TestCase):
    def test_disabled_llama_metrics_are_identified_without_modifying_the_engine(self):
        from token_speedometer.adapters import probe_engine
        def respond(url,*args,**kwargs):
            if url.endswith("/props"):return json.dumps({"default_generation_settings":{},"total_slots":1})
            if url.endswith("/v1/models"):return json.dumps({"data":[{"id":"local"}]})
            raise OSError("not exposed")
        with patch("token_speedometer.adapters.fetch",side_effect=respond):
            found=probe_engine(validate_config({}))
        self.assertEqual(found["backend"],"llamacpp");self.assertTrue(found["_metrics_disabled"])

class NativeEventTests(unittest.TestCase):
    def test_only_native_statistics_are_retained(self):
        event={"data":{"type":"llm.prediction.output","modelIdentifier":"local","output":"PRIVATE-OUTPUT","stats":{"tokensPerSecond":53.25,"timeToFirstTokenSec":1}}}
        value=event_timing(event,"http://127.0.0.1:1234",1)
        self.assertEqual(value['write']['rate'],53.25);self.assertIsNone(value['read']['rate'])
        self.assertNotIn('PRIVATE-OUTPUT',json.dumps(value))
        for bad in (float('nan'),-1,'30',True):
            event['data']['stats']['tokensPerSecond']=bad;self.assertIsNone(event_timing(event,'local',1))
    def test_single_token_event_clears_previous_speed_without_recording_zero(self):
        stats={"tokensPerSecond":42.5,"predictedTokensCount":12}
        event={"data":{"type":"llm.prediction.output","modelIdentifier":"local","stats":stats}}
        store=EventStore()
        store.observe(event_timing(event,"local",1))
        self.assertEqual(store.sample()["write"]["rate"],42.5)
        stats.update(tokensPerSecond=0,predictedTokensCount=1)
        store.observe(event_timing(event,"local",2))
        value=store.sample()
        self.assertEqual(value["observed_at"],2)
        self.assertIsNone(value["write"]["rate"])
        self.assertFalse(value["write"]["new"])
        self.assertEqual(value["write"]["kind"],"Awaiting timing")
        stats.update(predictedTokensCount=2)
        self.assertEqual(event_timing(event,"local",3)["write"]["rate"],0)

    def test_subscriber_receives_timing_without_proxy_or_client_changes(self):
        store=EventStore();calls=[]
        script='import json,time;print(json.dumps({"data":{"type":"llm.prediction.output","modelIdentifier":"native","stats":{"tokensPerSecond":71.0},"output":"discard"}}),flush=True);time.sleep(20)'
        def spawn(args,**kwargs):
            calls.append(args);return subprocess.Popen([sys.executable,'-u','-c',script],**kwargs)
        events=StudioEvents(store,locator=lambda:Path(sys.executable),popen=spawn)
        try:
            events.update([{'engine':'LM Studio','online':True,'upstream':'http://127.0.0.1:23456'}])
            deadline=time.monotonic()+4
            while time.monotonic()<deadline and store.sample(upstream='http://127.0.0.1:23456')['write']['rate'] is None:time.sleep(.02)
            self.assertEqual(store.sample(upstream='http://127.0.0.1:23456')['write']['rate'],71)
            self.assertIn('--port',calls[0]);self.assertEqual(calls[0][-1],'23456')
            self.assertNotIn('daemon',calls[0]);self.assertNotIn('start',calls[0])
        finally:events.close()

@unittest.skipUnless(os.name=='nt','Native Windows shortcut integration')
class ShortcutTests(unittest.TestCase):
    def test_native_shortcut_metrics_enable_and_exact_argument_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary).resolve();link=root/'llama-test.lnk'
            from token_speedometer.metrics_setup import powershell
            target=str(root/'llama-server.exe');Path(target).write_bytes(b'Non-executed shortcut fixture')
            original='--host 127.0.0.1 --port 28763 --api-key PRIVATE-LOCAL-KEY'
            script='$r=[Console]::In.ReadToEnd() | ConvertFrom-Json;$s=(New-Object -ComObject WScript.Shell).CreateShortcut($r.path);$s.TargetPath=$r.target;$s.Arguments=$r.args;$s.Save()'
            powershell(script,{'path':str(link),'target':target,'args':original})
            shortcuts=MetricsShortcuts([root]);proposal=shortcuts.proposals()[0]
            record={'path':str(link),'target':target,'before_hash':sha(original),'after_hash':sha(proposal['new'])}
            self.assertNotIn('PRIVATE-LOCAL-KEY',json.dumps(record))
            shortcuts.write(proposal,proposal['new'],record['before_hash'])
            self.assertTrue(shortcuts.read()[0]['args'].endswith(' --metrics'))
            self.assertEqual(shortcuts.restore([record]),[]);self.assertEqual(shortcuts.read()[0]['args'],original)
