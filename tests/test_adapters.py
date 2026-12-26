import json
import unittest
from unittest.mock import patch
from token_speedometer.adapters import response_timing, MetricsAdapter, detect, series
from token_speedometer.config import validate_config
from token_speedometer.state import EventStore
from token_speedometer.vllm_core import parse_metrics

class AdapterTests(unittest.TestCase):
    def test_ollama_native_nanoseconds_not_polling_time(self):
        payload = {"done": True, "model": "coder", "prompt_eval_count": 2000, "prompt_eval_duration": 800000000,
                   "eval_count": 150, "eval_duration": 3000000000}
        value = response_timing(payload, "ollama", "", 800)
        self.assertEqual(value["read"]["rate"], 2500)
        self.assertEqual(value["write"]["rate"], 50)
        self.assertEqual(value["observed_at"], 800)
    def test_ollama_cached_prompt_uses_only_new_tokens(self):
        payload = {"done": True, "prompt_eval_count": 512, "prompt_eval_duration": 5000000,
                   "eval_count": 8, "eval_duration": 70000000}
        for cached, expected in ((0, 102400), (486, 5200), (511, 200), (512, None),
                                 (-1, None), (513, None), ("bad", None), (True, None)):
            with self.subTest(cached=cached):
                payload["prompt_eval_cached_count"] = cached
                value = response_timing(payload, "ollama", "", 1)
                self.assertEqual(value["read"]["rate"], expected)
                self.assertAlmostEqual(value["write"]["rate"], 8 / .07)

    def test_ollama_no_interval_cannot_create_a_peak(self):
        for n in (0, 1):
            value = response_timing({"done": True, "eval_count": n, "eval_duration": 1000,
                                     "prompt_eval_count": 1, "prompt_eval_duration": 5000000},
                                    "ollama", "", 1)
            self.assertIsNone(value["write"]["rate"])
            self.assertIsNone(value["write"]["updated_at"])
            self.assertFalse(value["write"]["new"])
            self.assertEqual(value["read"]["rate"], 200)

    def test_llama_prefers_engine_reported_rates(self):
        value = response_timing({"timings": {"prompt_per_second": 1500, "predicted_per_second": 51}}, "llamacpp", "m", 0)
        self.assertEqual(value["read"]["rate"], 1500)
        self.assertEqual(value["write"]["rate"], 51)
    def test_llama_capture_uses_native_interval_and_skips_single_token(self):
        timings = {"predicted_n": 8, "predicted_ms": 35, "predicted_per_token_ms": 5}
        value = response_timing({"timings": timings}, "llamacpp", "m", 1)
        self.assertEqual(value["write"]["rate"], 200)
        timings = {"prompt_per_second": 900, "predicted_n": 1, "predicted_ms": .001,
                   "predicted_per_second": 0}
        value = response_timing({"timings": timings}, "llamacpp", "m", 2)
        self.assertIsNone(value["write"]["rate"])
        self.assertEqual(value["read"]["rate"], 900)

    def test_hook_excludes_first_token_once(self):
        value = response_timing({"token_speedometer": {"uncached_prompt_tokens": 2000, "prefill_seconds": .8,
            "output_tokens": 151, "decode_seconds": 3}}, "native", "m", 0)
        self.assertEqual(value["read"]["rate"], 2500)
        self.assertEqual(value["write"]["rate"], 50)
    def test_openai_usage_does_not_invent_native_timing(self):
        self.assertIsNone(response_timing({"usage": {"prompt_tokens": 2000, "completion_tokens": 150}}, "native", "m", 0))
    def test_zero_duration_missing_fields_do_not_divide_by_zero(self):
        value = response_timing({"done": True, "eval_duration": 0, "eval_count": 1}, "ollama", "m", 0)
        self.assertIsNone(value["write"]["rate"])
        self.assertIsNone(value["read"]["rate"])
    def test_model_labels_escape_and_filter(self):
        text = 'vllm:generation_tokens_total{model_name="a\\\\b"} 10\nvllm:generation_tokens_total{model_name="other"} 900'
        self.assertEqual(parse_metrics(text, "a\\b").generated, 10)
        self.assertEqual(parse_metrics(text).generated, 910)
    def test_model_absent_is_unavailable(self):
        with self.assertRaises(ValueError):
            parse_metrics('vllm:generation_tokens_total{model_name="other"} 900', "wanted")
    def test_auto_detect_ollama_even_when_metrics_404(self):
        def fake(url, *_args, **_kwargs):
            if url.endswith("/metrics"):
                raise OSError("404")
            return '{"models":[]}' if url.endswith('/api/tags') else '{"version":"1.0"}'
        with patch("token_speedometer.adapters.fetch", side_effect=fake):
            result = detect(validate_config({"upstream": "http://127.0.0.1:11434"}))
        self.assertEqual(result["backend"], "ollama")
    def test_llama_idle_holds_previous_engine_timing(self):
        metrics = "\n".join(f"{k} {v}" for k, v in {
            "llamacpp:prompt_tokens_total": 2000, "llamacpp:prompt_seconds_total": 1,
            "llamacpp:tokens_predicted_total": 100, "llamacpp:tokens_predicted_seconds_total": 2}.items())
        adapter = MetricsAdapter()
        first = adapter.sample(metrics, {"backend": "llamacpp", "model": ""}, 1)
        later = adapter.sample(metrics, {"backend": "llamacpp", "model": ""}, 99)
        self.assertEqual(first["write"]["rate"], 50)
        self.assertEqual(later["write"]["rate"], 50)
        self.assertEqual(later["write"]["updated_at"], 1)
        self.assertFalse(later["write"]["new"])
    def test_unsafe_urls_rejected(self):
        for url in ["file:///tmp/a", "http://user:pass@localhost", "http://localhost?key=secret"]:
            with self.assertRaises(ValueError):
                validate_config({"upstream": url})
    def test_store_model_selection_and_privacy(self):
        store = EventStore()
        for name, now in [("one", 1), ("two", 2)]:
            store.observe(response_timing({"done": True, "eval_count": 100, "eval_duration": 2000000000},
                                         "ollama", name, now))
        self.assertEqual(store.sample()["model"], "two")
        self.assertEqual(store.sample("one")["model"], "one")
        self.assertNotIn("prompt", json.dumps(store.sample()))

    def test_store_rejects_response_from_old_connection(self):
        store = EventStore()
        old_epoch = store.epoch
        store.clear()
        value = response_timing({"done":True,"eval_count":100,"eval_duration":1000000000}, "ollama","old",0)
        store.observe(value, old_epoch)
        self.assertIsNone(store.sample()["write"]["rate"])

class LlamaMetricsTests(unittest.TestCase):
    def setUp(self):
        self.adapter = MetricsAdapter()

    def poll(self, now, tokens, seconds, write=None, prompt=512, duration=.016, read=None):
        fields = dict(prompt_tokens_total=prompt, prompt_seconds_total=duration,
                      tokens_predicted_total=tokens, tokens_predicted_seconds_total=seconds,
                      prompt_tokens_seconds=read, predicted_tokens_seconds=write)
        text = "\n".join(f"llamacpp:{k} {v}" for k, v in fields.items() if v is not None)
        return self.adapter.sample(text, {"backend": "llamacpp"}, now)

    def test_native_gauges_preserve_decode_intervals_and_precise_prefill(self):
        self.poll(0, 0, 0, 0, prompt=0, duration=0, read=0)
        value = self.poll(1, 128, .3, 423.333, read=31999.4)
        self.assertEqual(value["read"]["rate"], 31999.4)
        self.assertEqual(value["write"]["rate"], 423.333)
        self.assertEqual(value["read"]["kind"], "Batch prefill")
        self.assertEqual(value["write"]["kind"], "Native decode")

    def test_multiple_replies_use_server_weighted_rate(self):
        self.poll(0, 0, 0, 0)
        # Two completions of 8 and 12 tokens mean 18 intervals, not 19.
        value = self.poll(1, 20, .05, 360)
        self.assertEqual(value["write"]["rate"], 360)

    def test_single_token_and_consumed_gauges_cannot_create_a_peak(self):
        self.poll(0, 0, 0, 0)
        self.assertIsNone(self.poll(1, 1, .000001, 0)["write"]["rate"])
        self.assertIsNone(self.poll(2, 3, .000003, 0)["write"]["rate"])
        self.assertIsNone(self.poll(3, 11, .020003, 0)["write"]["rate"])
        self.assertEqual(self.poll(4, 19, .040003, 350)["write"]["rate"], 350)

    def test_missing_or_invalid_gauge_on_known_server_is_not_a_counter_sample(self):
        self.poll(0, 0, 0, 0)
        for i, bad in enumerate((None, "NaN", "+Inf", -1), 1):
            self.assertIsNone(self.poll(i, 8*i, .02*i, bad)["write"]["rate"])
        self.assertEqual(self.poll(5, 40, .1, 350)["write"]["rate"], 350)
        # A different build after restart may only expose counters.
        self.poll(6, 0, 0)
        self.assertEqual(self.poll(7, 100, 2)["write"]["rate"], 50)

    def test_rounded_time_and_idle_scrapes_keep_only_fresh_measurements(self):
        self.poll(0, 9000, 10000, 0)
        fresh = self.poll(1, 9008, 10000, 350)
        self.assertEqual(fresh["write"]["rate"], 350)
        for now, rate in ((2, 0), (3, 9999)):
            held = self.poll(now, 9008, 10000, rate)
            self.assertEqual(held["write"]["rate"], 350)
            self.assertEqual(held["write"]["updated_at"], 1)
            self.assertFalse(held["write"]["new"])

    def test_counter_only_server_uses_existing_delta_without_guessing_request_count(self):
        self.poll(0, 100, 2)
        value = self.poll(1, 200, 4, prompt=1024, duration=.032)
        self.assertEqual(value["write"]["rate"], 50)
        self.assertEqual(value["read"]["rate"], 32000)
        self.assertIsNone(self.poll(2, 201, 4.000001, prompt=1024, duration=.032)["write"]["rate"])

    def test_reset_clears_prior_readings_and_excludes_startup_history(self):
        self.poll(1, 100, 2, 0)
        self.poll(2, 120, 2.05, 380)
        value = self.poll(3, 0, 0, 0, prompt=0, duration=0, read=0)
        for key in ("read", "write"):
            self.assertIsNone(value[key]["rate"])
            self.assertFalse(value[key]["new"])
        self.assertEqual(self.poll(4, 8, .02, 350)["write"]["rate"], 350)

    def test_session_skips_one_token_and_consumed_write_intervals(self):
        from token_speedometer.session import SessionHistory
        history = SessionHistory()
        for sample in (self.poll(0, 0, 0, 0), self.poll(1, 8, .02, 350),
                       self.poll(2, 9, .020001, 0), self.poll(3, 17, .040001, 0),
                       self.poll(4, 25, .065001, 280), self.poll(5, 25, .065001, 0)):
            history.observe(sample, {})
        self.assertEqual(history.snapshot("peak")["write"]["rates"], (350, 280))
        self.assertEqual(history.snapshot("average")["write"]["summary"], 315)

    def test_independent_phase_updates_and_external_prompt_scrape(self):
        self.poll(0, 0, 0, 0, prompt=0, duration=0, read=0)
        first = self.poll(1, 0, 0, 0, read=0)
        self.assertEqual(first["read"]["rate"], 32000)
        later = self.poll(2, 8, .02, 350, read=99999)
        self.assertEqual(later["read"]["updated_at"], 1)
        self.assertFalse(later["read"]["new"])
        self.assertEqual(later["write"]["updated_at"], 2)

    def test_selected_model_and_multiple_series_never_sum_speeds(self):
        def scrape(models, config):
            lines = [f'llamacpp:{k}{{model_name="{m}"}} {v}'
                     for m, n, s, g in models for k, v in
                     dict(prompt_tokens_total=n, prompt_seconds_total=s, tokens_predicted_total=n,
                          tokens_predicted_seconds_total=s, predicted_tokens_seconds=g).items()]
            return self.adapter.sample("\n".join(lines), config, 1)
        for model, expected in (("first", 90), ("", 75)):
            config = {"backend": "llamacpp", "model": model}
            scrape([("first", 0, 0, 0), ("second", 0, 0, 0)], config)
            result = scrape([("first", 10, .1, 90), ("second", 20, .3, 60)], config)
            self.assertAlmostEqual(result["write"]["rate"], expected)
