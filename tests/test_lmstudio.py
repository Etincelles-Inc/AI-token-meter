from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from token_speedometer.adapters import detect, models, probe_connection, response_timing
from token_speedometer.capabilities import build_report
from token_speedometer.config import validate_config
from token_speedometer.idle_display import IdleDisplay
from token_speedometer.proxy import CaptureProxy
from token_speedometer.state import EventStore
from token_speedometer.stream_records import StreamRecords


def native(speed=42.125):
    return {"model_instance_id": "loaded-instance", "output": [{"type": "message", "content": "PRIVATE_REPLY"}],
            "stats": {"input_tokens": 2000, "total_output_tokens": 150,
                      "tokens_per_second": speed, "time_to_first_token_seconds": 0.8,
                      "model_load_time_seconds": 2}}


def catalogue():
    return {"models": [
        {"key": "publisher/coder", "type": "llm", "loaded_instances": [{"id": "loaded-instance"}]},
        {"key": "publisher/embed", "type": "embedding", "loaded_instances": []},
        {"key": "publisher/decision", "type": "decision", "loaded_instances": []}]}


class LmStudioTimingTests(unittest.TestCase):
    def test_v1_uses_reported_speed_without_ttft_or_token_recalculation(self):
        value = response_timing(native(), "lmstudio", "publisher/coder", 100)
        self.assertEqual(value["write"]["rate"], 42.125)
        self.assertIsNone(value["read"]["rate"])
        self.assertEqual(value["model"], "publisher/coder")
        report = build_report({"backend": "lmstudio"}, value)
        self.assertEqual((report["read"], report["write"], report["live_write"]),
                         ("not_reported", "reported", "not_reported"))
        self.assertNotIn("PRIVATE_REPLY", json.dumps(value))

    def test_final_sse_result_and_automatic_model_selection(self):
        value = response_timing({"type": "chat.end", "result": native()}, "lmstudio", "", 2)
        self.assertEqual(value["write"]["rate"], 42.125)
        self.assertEqual(value["model"], "loaded-instance")
        for event in [{"type": "message.delta", "content": "PRIVATE_REPLY"},
                      {"type": "prompt_processing.progress", "progress": 1},
                      {"type": "error", "error": {"message": "failure"}},
                      {"type": "chat.end", "result": None}]:
            self.assertIsNone(response_timing(event, "lmstudio", "m", 2))

    def test_v0_chat_and_text_completions(self):
        for kind in ("chat.completion", "text_completion"):
            value = response_timing({"object": kind, "model": "response-alias", "choices": [],
                                     "stats": {"tokens_per_second": 51, "time_to_first_token": .8,
                                               "generation_time": 3}}, "lmstudio", "request-alias", 2)
            self.assertEqual(value["write"]["rate"], 51)
            self.assertEqual(value["model"], "request-alias")
            self.assertIsNone(value["read"]["rate"])

    def test_no_generation_interval_in_v0_v1_and_streaming_results(self):
        for count in (0, 1):
            v1 = native(0)
            v1["stats"]["total_output_tokens"] = count
            v0 = {"model": "m", "stats": {"tokens_per_second": 0},
                  "usage": {"completion_tokens": count}}
            for payload in (v0, v1, {"type": "chat.end", "result": v1}):
                value = response_timing(payload, "lmstudio", "", 2)
                self.assertTrue(value["capabilities"]["write"])
                self.assertIsNone(value["read"]["updated_at"])
                self.assertIsNone(value["write"]["rate"])
                self.assertIsNone(value["write"]["updated_at"])
                self.assertFalse(value["write"]["new"])
                self.assertEqual(value["write"]["kind"], "Awaiting timing")

    def test_missing_or_invalid_speed_does_not_create_a_measurement(self):
        for speed in (None, True, False, "51", {}, -1, 10**400, float("inf"), float("nan")):
            with self.subTest(speed=speed):
                value = response_timing(native(speed), "lmstudio", "m", 2)
                self.assertIsNone(value["write"]["rate"])
                self.assertFalse(value["capabilities"]["write"])
        value = native(); del value["stats"]["tokens_per_second"]
        self.assertIsNone(response_timing(value, "lmstudio", "m", 2)["write"]["rate"])
        self.assertEqual(response_timing(native(0), "lmstudio", "m", 2)["write"]["rate"], 0)

    def test_generic_openai_usage_and_other_engines_are_not_relabelled(self):
        for backend in ("native", "vllm", "ollama", "llamacpp"):
            self.assertIsNone(response_timing(native(), backend, "m", 0))
        self.assertIsNone(response_timing({"model": "m", "usage": {"completion_tokens": 150}}, "lmstudio", "m", 0))

    def test_idle_zeroes_available_write_but_preserves_unavailable_read(self):
        idle = IdleDisplay()
        value = response_timing(native(), "lmstudio", "m", 1)
        idle.apply(1, value)
        result = idle.apply(6, value)
        self.assertEqual(result["write"]["rate"], 0)
        self.assertIsNone(result["read"]["rate"])
        value = response_timing(native(40), "lmstudio", "m", 7)
        self.assertEqual(idle.apply(7, value)["write"]["rate"], 40)


class LmStudioDiscoveryTests(unittest.TestCase):
    config = {"backend": "lmstudio", "upstream": "http://127.0.0.1:1234"}

    def test_v1_filters_non_generators_and_includes_loaded_instance_ids(self):
        with patch("token_speedometer.adapters.fetch", return_value=json.dumps(catalogue())) as fetch:
            self.assertEqual(models(self.config), ["publisher/coder", "loaded-instance"])
        self.assertEqual(fetch.call_args.args[0], self.config["upstream"] + "/api/v1/models")

    def test_v0_fallback_on_missing_v1_and_vlm_discovery(self):
        entries = [{"id": name, "type": kind, "state": "loaded", "compatibility_type": "gguf"}
                   for name, kind in [("coder", "llm"), ("vision", "vlm"), ("embed", "embeddings")]]
        for status in (404, 405):
            with patch("token_speedometer.adapters.fetch", side_effect=[
                    urllib.error.HTTPError("url", status, "missing", {}, None), json.dumps({"data": entries})]) as fetch:
                self.assertEqual(models(self.config), ["coder", "vision"])
                self.assertTrue(fetch.call_args.args[0].endswith("/api/v0/models"))

    def test_auth_and_server_errors_do_not_silently_fall_back(self):
        for status in (401, 403, 429, 500):
            with patch("token_speedometer.adapters.fetch", side_effect=urllib.error.HTTPError("url", status, "error", {}, None)) as fetch:
                with self.assertRaises(urllib.error.HTTPError):
                    models(self.config)
                self.assertEqual(fetch.call_count, 1)

    def test_generic_openai_model_list_is_not_accepted_as_native(self):
        for payload in ({"data": [{"id": "m"}]}, {"models": [{"key": "m", "type": "llm"}]}, [], {"error": "bad"}):
            with patch("token_speedometer.adapters.fetch", return_value=json.dumps(payload)):
                with self.assertRaises(ValueError):
                    models(self.config)

    def test_connection_probe_is_read_only_and_does_not_claim_timing(self):
        with patch("token_speedometer.adapters.fetch", return_value=json.dumps(catalogue())) as fetch:
            resolved, value = probe_connection(validate_config(self.config))
        self.assertEqual(fetch.call_count, 1)
        report = build_report(resolved, value)
        self.assertEqual(report["engine"], "LM Studio")
        self.assertEqual(report["connection"], "connected")
        self.assertEqual(report["write"], "unverified")

    def test_auto_detection_uses_native_catalogue_not_just_openai_routes(self):
        def fake(url, *args, **kwargs):
            if url.endswith("/api/v1/models"):
                return json.dumps(catalogue())
            raise OSError("not available")
        with patch("token_speedometer.adapters.fetch", side_effect=fake):
            resolved = detect({**self.config, "backend": "auto"})
        self.assertEqual(resolved["backend"], "lmstudio")
        with patch("token_speedometer.adapters.fetch", return_value='{"data":[{"id":"generic"}]}'):
            with self.assertRaises(RuntimeError):
                detect({**self.config, "backend": "auto"})

    def test_default_auto_search_includes_lmstudio_port(self):
        def fake(url, *args, **kwargs):
            if url == "http://127.0.0.1:1234/api/v1/models":
                return '{"models": []}'
            raise OSError("not available")
        with patch("token_speedometer.adapters.fetch", side_effect=fake):
            resolved = detect(validate_config({}))
        self.assertEqual(resolved["upstream"], self.config["upstream"])


class StreamRecordTests(unittest.TestCase):
    def test_multiline_named_sse_with_crlf_comments_and_split_unicode(self):
        wire = ': keepalive\r\nevent: chat.end\r\ndata: {"word":\r\ndata: "café"}\r\n\r\n'.encode()
        for size in (1, 2, 7, 10000):
            decoder = StreamRecords(sse=True)
            records = []
            for offset in range(0, len(wire), size):
                records.extend(decoder.feed(wire[offset:offset+size]))
            records.extend(decoder.finish())
            self.assertEqual([json.loads(record) for record in records], [{"word": "café"}])

    def test_ndjson_incomplete_last_line_and_cr_delimiters(self):
        decoder = StreamRecords()
        self.assertEqual(decoder.feed(b'{"one":1}\r\n{"two":2}\r'), [b'{"one":1}', b'{"two":2}'])
        self.assertEqual(decoder.feed(b'\n{"three":3}'), [])
        self.assertEqual(decoder.finish(), [b'{"three":3}'])

    def test_oversized_sse_event_is_discarded_including_plausible_tail(self):
        decoder = StreamRecords(sse=True, limit=32)
        self.assertEqual(decoder.feed(b'data: ' + b'x'*40 + b'\ndata: {"forged":1}\n\n'), [])
        self.assertEqual(decoder.feed(b'data: {"valid":1}\n\n'), [b'{"valid":1}'])
        decoder = StreamRecords(sse=True, limit=32)
        self.assertEqual(decoder.feed(b'data: 123456789012345\ndata: 123456789012345\n\n'), [])

    def test_oversized_ndjson_line_does_not_turn_its_tail_into_a_record(self):
        decoder = StreamRecords(limit=16)
        self.assertEqual(decoder.feed(b'x'*20), [])
        self.assertEqual(decoder.feed(b'{"forged":1}\n{"valid":1}\n'), [b'{"valid":1}'])


class LmStudioProxyTests(unittest.TestCase):
    def setUp(self):
        outer = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                outer.request_body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.request_auth = self.headers.get("Authorization")
                value = native()
                streaming = self.path.endswith("stream")
                encoded = json.dumps(value).encode()
                if streaming:
                    # A named SSE event with multiple data lines and a private output delta.
                    outer.expected = (b'event: message.delta\ndata: {"type":"message.delta","content":"PRIVATE_DELTA"}\n\n'
                                      b'event: chat.end\ndata: {"type":"chat.end",\ndata: "result":' + encoded + b'}\n\n')
                else:
                    outer.expected = encoded
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream" if streaming else "application/json")
                self.end_headers()
                for offset in range(0, len(outer.expected), 13):
                    self.wfile.write(outer.expected[offset:offset+13]); self.wfile.flush()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.store = EventStore()
        self.config = {"backend": "lmstudio", "upstream": f"http://127.0.0.1:{self.server.server_port}"}
        self.proxy = CaptureProxy(lambda: self.config, self.store, 0)
        self.proxy.start()

    def tearDown(self):
        self.proxy.close(); self.server.shutdown(); self.server.server_close()

    def test_json_and_stream_forwarding_and_native_stats(self):
        for path in ("/api/v1/chat", "/api/v1/stream"):
            with self.subTest(path=path):
                self.store.clear()
                body = b'{"model":"publisher/coder","input":"PRIVATE_INPUT"}'
                request = urllib.request.Request(f"http://127.0.0.1:{self.proxy.port}"+path, data=body,
                    headers={"Content-Type":"application/json", "Authorization":"Bearer PRIVATE_KEY"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.read(), self.expected)
                self.assertEqual(self.request_body, body)
                self.assertEqual(self.request_auth, "Bearer PRIVATE_KEY")
                value = self.store.sample("publisher/coder")
                self.assertEqual(value["write"]["rate"], 42.125)
                self.assertIsNone(value["read"]["rate"])
                for text in ("PRIVATE_INPUT", "PRIVATE_KEY", "PRIVATE_REPLY", "PRIVATE_DELTA"):
                    self.assertNotIn(text, json.dumps(value))
