"""Customer-facing discovery, recovery, source isolation, and routing regressions."""
import concurrent.futures
import json
import os
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from token_speedometer.adapters import detect, fetch, probe_engine, response_timing
from token_speedometer.automatic import AutoMonitor
from token_speedometer.config import validate_config
from token_speedometer.controller import Controller
from token_speedometer.discovery import candidate_urls, discover, MAX_CANDIDATES
from token_speedometer.state import EventStore
from token_speedometer.proxy import CaptureProxy

class Engine:
    def __init__(self, kind="llamacpp", model="one"):
        self.kind, self.model, self.tokens, self.active, self.headers = kind, model, 0, 0, []
        outer = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                outer.headers.append((self.path, self.headers.get("Authorization")))
                if self.path == "/metrics" and outer.kind in ("llamacpp", "vllm"):
                    if outer.kind == "llamacpp":
                        value = "\n".join(f"llamacpp:{k} {v}" for k,v in {
                            "prompt_tokens_total":outer.tokens*20,"prompt_seconds_total":outer.tokens/100,
                            "tokens_predicted_total":outer.tokens,"tokens_predicted_seconds_total":outer.tokens/50,
                            "requests_processing":outer.active}.items())
                    else:
                        value = "\n".join(f'vllm:{k}{{model_name="{outer.model}"}} {v}' for k,v in {
                            "generation_tokens_total":outer.tokens,"prompt_tokens_total":outer.tokens*20,
                            "num_requests_running":outer.active,"num_requests_waiting":0}.items())
                    body=value.encode(); content="text/plain"
                elif self.path == "/v1/models" and outer.kind in ("llamacpp","vllm"):
                    body=json.dumps({"data":[{"id":outer.model}]}).encode();content="application/json"
                elif self.path == "/api/version" and outer.kind=="ollama":
                    body=b'{"version":"0.12.0"}';content="application/json"
                elif self.path == "/api/tags" and outer.kind=="ollama":
                    body=json.dumps({"models":[{"name":outer.model}]}).encode();content="application/json"
                else:
                    self.send_error(404);return
                self.send_response(200);self.send_header("Content-Type",content)
                self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
    def close(self):
        self.server.shutdown();self.server.server_close();self.thread.join(2)

class DiscoveryTests(unittest.TestCase):
    def test_custom_listener_ipv4_ipv6_and_proxy_exclusion_are_bounded(self):
        addresses=[("0.0.0.0",23456),("::",23457),("127.0.0.1",18630),("192.168.1.5",23458)]
        addresses += [("127.0.0.1",p) for p in range(30000,30400)]
        with patch("token_speedometer.discovery.listening_addresses",return_value=addresses):
            found=candidate_urls(validate_config({}))
        self.assertIn("http://127.0.0.1:23456",found)
        self.assertIn("http://[::1]:23457",found)
        self.assertIn("http://192.168.1.5:23458",found)
        self.assertNotIn("http://127.0.0.1:18630",found)
        self.assertLessEqual(len(found),MAX_CANDIDATES)

    @unittest.skipUnless(os.name == "nt", "Windows OS listener integration")
    def test_windows_listener_metadata_finds_custom_port_without_a_seed(self):
        engine=Engine()
        try:
            self.assertIn(engine.url,candidate_urls(validate_config({})))
        finally:engine.close()

    def test_non_http_listener_does_not_hide_a_healthy_engine(self):
        import http.client
        engine=Engine()
        try:
            def probe(config, timeout):
                if config["upstream"].endswith(":1"):
                    raise http.client.BadStatusLine("not HTTP")
                return probe_engine(config, timeout)
            with patch("token_speedometer.discovery.candidate_urls", return_value=["http://127.0.0.1:1",engine.url]):
                found=discover(validate_config({}),probe)
            self.assertEqual([x["upstream"] for x in found],[engine.url])
        finally:engine.close()

    def test_real_protocol_detection_on_an_arbitrary_port(self):
        engine=Engine()
        try:
            config=validate_config({})
            with patch("token_speedometer.discovery.candidate_urls",return_value=[engine.url]):
                found=discover(config,probe_engine)
            self.assertEqual([(x["backend"],x["upstream"],x["_models"]) for x in found],
                             [("llamacpp",engine.url,["one"])])
        finally:engine.close()

    def test_saved_credential_is_never_sent_to_another_discovered_port(self):
        first,second=Engine(),Engine()
        try:
            config=validate_config({"upstream":first.url,"auth_env":"METER_TEST_KEY"})
            with patch.dict(os.environ,{"METER_TEST_KEY":"private-test-value"}), \
                 patch("token_speedometer.discovery.candidate_urls",return_value=[first.url,second.url]):
                self.assertEqual(len(discover(config,probe_engine)),2)
            self.assertTrue(any(key=="Bearer private-test-value" for _,key in first.headers))
            self.assertTrue(second.headers)
            self.assertTrue(all(key is None for _,key in second.headers))
        finally:first.close();second.close()

    def test_discovery_rejects_redirects_instead_of_contacting_another_host(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                self.send_response(302);self.send_header("Location","http://192.0.2.1:1234/leak");self.end_headers()
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with self.assertRaises(urllib.error.HTTPError):
                fetch(f"http://127.0.0.1:{server.server_port}/metrics",{"_discovery":True},timeout=.3)
        finally:server.shutdown();server.server_close();thread.join(2)

    def test_other_meter_proxy_is_not_mistaken_for_an_engine(self):
        engine=Engine()
        proxy=CaptureProxy(lambda:{"backend":"llamacpp","upstream":engine.url},EventStore(),0)
        proxy.start()
        try:
            self.assertIsNone(probe_engine({"upstream":f"http://127.0.0.1:{proxy.port}","_discovery":True},timeout=.3))
        finally:proxy.close();engine.close()

    def test_generic_version_endpoint_is_not_sufficient_for_identification(self):
        with patch("token_speedometer.adapters.fetch",return_value='{"version":"1.0"}'):
            self.assertIsNone(probe_engine({"upstream":"http://127.0.0.1:12345"}))

class AutomaticTests(unittest.TestCase):
    def setUp(self):
        self.first,self.second=Engine(model="first"),Engine(model="second")
        self.store=EventStore();self.monitor=AutoMonitor(self.store)
        self.config=validate_config({})
        self.found=[{"backend":"llamacpp","upstream":e.url,"_models":[e.model],"_discovery":True} for e in (self.first,self.second)]
        self.monitor._merge(self.found)
        self.monitor.signature=tuple(self.config.get(k) for k in ("upstream","model","auth_env","proxy_port"))
        self.monitor.next_discovery=1000
    def tearDown(self):
        self.monitor.close();self.first.close();self.second.close()

    def test_two_servers_are_watched_and_new_activity_switches_the_dial(self):
        initial=self.monitor.sample(self.config,now=1)
        self.assertEqual(len(initial["connections"]),2)
        self.first.tokens=100
        value=self.monitor.sample(self.config,now=2)
        self.assertEqual(value["model"],"first")
        self.assertEqual(value["write"]["rate"],50)
        self.second.tokens=200
        value=self.monitor.sample(self.config,now=3)
        self.assertEqual(value["model"],"second")
        self.assertEqual(value["write"]["rate"],50)

    def test_opted_in_store_feed_attaches_before_slow_discovery_finishes(self):
        engine = Engine("ollama")
        ready, finish = threading.Event(), threading.Event()
        def slow_discovery(config, probe, stop):
            result = probe({**config, "upstream": engine.url, "_discovery": True}, .6)
            ready.set()
            finish.wait(5)
            return self.found + [result]
        try:
            self.config["automatic_setup"] = True
            self.monitor.next_discovery = 0
            with patch("token_speedometer.automatic.discover", side_effect=slow_discovery), \
                 patch("token_speedometer.package_identity.is_store_install", return_value=True):
                self.monitor.sample(self.config, now=1)
                self.assertTrue(ready.wait(3))
                result = self.monitor.sample(self.config, now=2)
                self.assertFalse(self.monitor.future.done())
                native = [v for v in result["connections"] if v["engine"] == "Ollama"]
                self.assertEqual(len(native), 1)
                self.assertTrue(native[0]["online"])
                self.assertNotIn("Enable Automatic setup", native[0]["message"])
                self.assertTrue(all(r["misses"] == 0 for r in self.monitor.connections.values()))
                finish.set()
                self.monitor.future.result(timeout=3)
                self.monitor.sample(self.config, now=3)
                self.assertEqual(len(self.monitor.connections), 3)
        finally:
            finish.set()
            engine.close()

    def test_rediscovery_does_not_consume_the_monitored_llama_rate(self):
        self.monitor.sample(self.config, now=1)
        self.first.headers.clear()
        self.first.model = "reloaded"
        self.monitor.next_discovery = 0
        with patch("token_speedometer.discovery.candidate_urls", return_value=[self.first.url]):
            self.monitor.sample(self.config, now=2)
            found = self.monitor.future.result(timeout=3)
        self.assertEqual(found[0]["_models"], ["reloaded"])
        self.assertEqual(sum(path == "/metrics" for path, _ in self.first.headers), 1)

    def test_rediscovery_keeps_metrics_only_server_without_model_catalogue(self):
        self.monitor.sample(self.config, now=1)
        self.monitor.next_discovery = 0
        with patch("token_speedometer.discovery.candidate_urls", return_value=[self.first.url]), \
             patch("token_speedometer.automatic.models", side_effect=OSError):
            self.monitor.sample(self.config, now=2)
            found = self.monitor.future.result(timeout=3)
        self.assertEqual(found[0]["backend"], "llamacpp")
        self.assertEqual(found[0]["_models"], [])

    def test_offline_engine_does_not_pin_auto_to_a_dead_connection(self):
        self.monitor.sample(self.config,now=1)
        self.first.tokens=100;self.monitor.sample(self.config,now=2)
        self.first.server.shutdown();self.first.server.server_close()
        self.second.active=1
        value=self.monitor.sample(self.config,now=3)
        self.assertEqual(value["model"],"second")
        self.assertTrue(value["online"])

    def test_discovery_adds_new_server_and_counter_reset_is_not_negative(self):
        self.monitor._merge(self.found[:1])
        self.monitor.sample(self.config,now=1)
        self.first.tokens=200;self.monitor.sample(self.config,now=2)
        self.monitor._merge(self.found)
        self.first.tokens=0;self.second.active=1
        value=self.monitor.sample(self.config,now=3)
        self.assertEqual(value["model"],"second")
        for c in value["connections"]:
            self.assertTrue(c["write"]["rate"] is None or c["write"]["rate"]>=0)

    def test_route_uses_the_requested_model_without_mutating_auto_preferences(self):
        self.monitor.sample(self.config,now=1)
        route=self.monitor.route("/v1/chat/completions","second")
        self.assertEqual(route["upstream"],self.second.url)
        self.assertEqual(self.config["backend"],"auto")
        self.assertEqual(self.config["model"],"")
        with self.assertRaises(RuntimeError):
            self.monitor.route("/api/chat","first")

    def test_discovery_failure_retries_without_configuration_changes(self):
        self.monitor.next_discovery=0
        with patch("token_speedometer.automatic.discover",return_value=self.found) as discover_call:
            self.monitor.sample(self.config,now=1)
            self.monitor.future.result(timeout=2)
            self.monitor.sample(self.config,now=2)
            self.monitor.sample(self.config,now=11)
            self.monitor.future.result(timeout=2)
        self.assertEqual(discover_call.call_count,2)
        self.assertEqual(self.config["backend"],"auto")

    def test_auto_uses_completion_time_even_without_a_new_write_rate(self):
        self.monitor.connections.clear()
        self.monitor._merge([{"backend": backend, "upstream": base}
                             for backend, base in (("ollama", self.first.url), ("lmstudio", self.second.url))])
        for record in self.monitor.connections.values():
            record["health_at"] = 1
        self.monitor.sample(self.config, now=1)

        def complete(backend, base, stamp, count):
            payload = ({"model": "m", "stats": {"tokens_per_second": 0 if count == 1 else 50,
                                                 "total_output_tokens": count}}
                       if backend == "lmstudio" else
                       {"done": True, "eval_count": count, "eval_duration": 1000})
            value = response_timing(payload, backend, "m", stamp)
            value["upstream"] = base
            self.store.observe(value)

        complete("lmstudio", self.second.url, 1.1, 10)
        self.assertEqual(self.monitor.sample(self.config, now=2)["backend"], "lmstudio")
        complete("ollama", self.first.url, 2.1, 1)
        result = self.monitor.sample(self.config, now=3)
        self.assertEqual(result["backend"], "ollama")
        self.assertIsNone(result["write"]["rate"])
        complete("ollama", self.first.url, 3.1, 4)
        complete("lmstudio", self.second.url, 3.2, 1)
        result = self.monitor.sample(self.config, now=4)
        self.assertEqual(result["backend"], "lmstudio")
        self.assertIsNone(result["write"]["rate"])
        self.monitor.sample(self.config, now=5)
        self.assertEqual(self.monitor.connections[("lmstudio", self.second.url)]["activity"], 3.2)

    def test_native_single_token_event_does_not_suggest_disconnected_setup(self):
        base = self.first.url
        self.monitor._merge([{"backend": "lmstudio", "upstream": base, "_models": ["m"]}])
        record = self.monitor.connections[("lmstudio", base)]
        record["health_at"] = 1
        with patch("token_speedometer.package_identity.is_store_install", return_value=True):
            self.monitor._sample_record(record, 1)
            self.assertEqual(record["value"]["model"], "Waiting for model activity")
            self.assertIn("Enable Automatic setup", record["value"]["message"])
            value = response_timing({"model": "m", "stats": {"total_output_tokens": 1,
                                     "tokens_per_second": 0}}, "lmstudio", "", 2)
            value["upstream"] = base
            self.store.observe(value)
            self.monitor._sample_record(record, 2)
        self.assertEqual(record["value"]["message"], value["message"])
        self.assertIsNone(record["value"]["write"]["rate"])

    def test_busy_native_server_keeps_feed_during_one_timeout_and_retries_next_poll(self):
        base = self.first.url
        self.monitor.config = {"automatic_setup": True}
        for backend in ("lmstudio", "ollama"):
            with self.subTest(backend=backend), patch("token_speedometer.package_identity.is_store_install", return_value=True):
                self.monitor._merge([{"backend": backend, "upstream": base}], partial=True)
                record = self.monitor.connections[(backend, base)]
                with patch("token_speedometer.registry.EngineSpec.check_health", side_effect=[
                        None, urllib.error.URLError(TimeoutError()), None, TimeoutError(), TimeoutError()]) as check:
                    self.monitor._sample_record(record, 10)
                    self.monitor._sample_record(record, 15)
                    self.assertTrue(self.monitor._public(record)["online"])
                    self.assertEqual(record["health_at"], 10)
                    self.monitor._sample_record(record, 16)
                    self.assertEqual(record["health_at"], 16)
                    self.monitor._sample_record(record, 21)
                    self.assertTrue(self.monitor._public(record)["online"])
                    self.monitor._sample_record(record, 28)
                    self.assertFalse(self.monitor._public(record)["online"])
                    self.assertEqual(check.call_count, 5)

    def test_lmstudio_catalogue_500_during_switch_preserves_first_completion(self):
        base = self.first.url
        self.monitor.config = {"automatic_setup": True}
        self.monitor._merge([{"backend": "lmstudio", "upstream": base}], partial=True)
        record = self.monitor.connections[("lmstudio", base)]
        fault = urllib.error.HTTPError(base + "/api/v1/models", 500, "Internal Server Error", {}, None)
        with patch("token_speedometer.registry.EngineSpec.check_health", side_effect=[None, fault, None]):
            self.monitor._sample_record(record, 10)
            self.monitor._sample_record(record, 15)
            # An offline report here kills the CLI subscriber and loses the next event.
            self.assertTrue(self.monitor._public(record)["online"])
            self.assertEqual(record["health_at"], 10)
            self.assertTrue(fault.closed)
            value = response_timing({"model": "32B", "stats": {"tokens_per_second": 10.56}},
                                    "lmstudio", "", 15.5)
            self.store.observe({**value, "upstream": base})
            self.monitor._sample_record(record, 16)
            self.assertEqual(record["health_at"], 16)
            self.assertEqual(record["value"]["model"], "32B")
            self.assertEqual(record["value"]["write"]["rate"], 10.56)

    def test_catalogue_error_grace_is_bounded_and_only_for_established_lmstudio_feeds(self):
        base = self.first.url
        for backend, enabled, status, age in [
                ("lmstudio", True, 500, None), ("lmstudio", True, 500, 12),
                ("lmstudio", False, 500, 5), ("lmstudio", True, 401, 5),
                ("lmstudio", True, 403, 5), ("ollama", True, 500, 5)]:
            with self.subTest(backend=backend, enabled=enabled, status=status, age=age):
                self.monitor.reset()
                self.monitor.config = {"automatic_setup": enabled}
                self.monitor._merge([{"backend": backend, "upstream": base}], partial=True)
                record = self.monitor.connections[(backend, base)]
                fault = urllib.error.HTTPError(base, status, "HTTP error", {}, None)
                with patch("token_speedometer.registry.EngineSpec.check_health", side_effect=[None, fault] if age else [fault]):
                    if age:
                        self.monitor._sample_record(record, 10)
                    self.monitor._sample_record(record, 10 + (age or 0))
                self.assertFalse(self.monitor._public(record)["online"])

    def test_timeout_cannot_start_a_feed_or_hide_a_disconnected_server(self):
        base = self.first.url
        self.monitor._merge([{"backend": "lmstudio", "upstream": base}], partial=True)
        record = self.monitor.connections[("lmstudio", base)]
        self.monitor.config = {"automatic_setup": True}
        with patch("token_speedometer.registry.EngineSpec.check_health", side_effect=[
                TimeoutError(), None, ConnectionRefusedError(), None, TimeoutError()]):
            self.monitor._sample_record(record, 6)
            self.assertFalse(self.monitor._public(record)["online"])
            self.monitor._sample_record(record, 7)
            self.monitor._sample_record(record, 12)
            self.assertFalse(self.monitor._public(record)["online"])
            self.monitor._sample_record(record, 13)
            self.monitor.config["automatic_setup"] = False
            self.monitor._sample_record(record, 18)
            self.assertFalse(self.monitor._public(record)["online"])

    def test_capture_measurements_are_isolated_by_endpoint_even_with_same_model(self):
        for source,seconds in ((self.first.url,1),(self.second.url,2)):
            value=response_timing({"done":True,"model":"shared","eval_count":100,
                                  "eval_duration":seconds*1000000000},"ollama","",1)
            value["upstream"]=source
            self.store.observe(value)
        self.assertEqual(self.store.sample("shared",self.first.url)["write"]["rate"],100)
        self.assertEqual(self.store.sample("shared",self.second.url)["write"]["rate"],50)
        key=self.store.begin("ollama","shared",self.first.url)
        self.assertEqual(self.store.sample("shared",self.second.url)["active"],0)
        self.store.finish(key)

    def test_vllm_model_changes_select_busy_model_automatically(self):
        other=Engine("vllm","alpha")
        try:
            self.monitor._merge([{"backend":"vllm","upstream":other.url,"_discovery":True}])
            self.first.active=self.second.active=0
            other.active=1
            value=self.monitor.sample(self.config,now=1)
            self.assertEqual(value["model"],"alpha")
            other.model="beta"
            value=self.monitor.sample(self.config,now=2)
            self.assertEqual(value["model"],"beta")
        finally:other.close()

class PreferenceTests(unittest.TestCase):
    def test_view_settings_do_not_convert_auto_to_a_fixed_engine(self):
        controller=Controller(validate_config({}))
        try:
            controller.update_view_settings(appearance="dark")
            self.assertEqual(controller.get_config()["backend"],"auto")
        finally:controller.close()
