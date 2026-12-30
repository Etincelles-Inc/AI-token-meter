import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from token_speedometer.adapters import observation, ollama_timing
from token_speedometer.lmstudio_events import event_timing
from token_speedometer.config import load_config, save_config, validate_config
from token_speedometer.controller import Controller
from token_speedometer.gui import history_labels, write_limit, dial_extent, number
from token_speedometer.idle_display import IdleDisplay
from token_speedometer.session import SessionHistory, graph_points
from token_speedometer.state import EventStore, empty


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.history = SessionHistory()
        self.config = {"backend": "llamacpp", "upstream": "http://localhost:8000"}

    def test_slow_models_keep_readable_scales_and_zero_never_draws_a_circle(self):
        self.assertEqual(number(.08), "0.08")
        self.assertEqual(number(.002), "<0.01")
        self.assertEqual(number(1.38), "1.38")
        self.assertEqual(number(6.01), "6.01")
        self.assertEqual(write_limit(174, (165,)), 200)
        self.assertEqual(write_limit(1.94, (2.2,)), 5)
        self.assertEqual(write_limit(.08, ()), 5)
        self.assertEqual(write_limit(0, (4.4,)), 5)
        self.assertEqual(dial_extent(.08/100), 0)
        self.assertEqual(dial_extent(0), 0)
        self.assertAlmostEqual(dial_extent(.08/5), 2.88)
        self.assertEqual(dial_extent(1), 180)

    def feed(self, stamp, read=900, write=60, model="A", **kw):
        sample = observation(read, write, "llama.cpp", model, "Engine time", stamp, **kw)
        self.history.observe(sample, self.config)
        return sample

    def test_peak_and_average_span_session_after_window_scroll(self):
        self.feed(1, 1000, 500)
        for stamp in range(2, 62):
            self.feed(stamp, stamp, 50)
        peak = self.history.snapshot("peak")
        average = self.history.snapshot("average")
        self.assertEqual(peak["read"]["rates"], tuple(range(2, 62)))
        self.assertEqual(peak["read"]["summary"], 1000)
        self.assertEqual(peak["write"]["summary"], 500)
        self.assertAlmostEqual(average["read"]["summary"], (1000 + sum(range(2, 62))) / 61)
        self.assertAlmostEqual(average["write"]["summary"], (500 + 60*50) / 61)
        self.assertEqual(history_labels(peak["read"], 0), ("Reading 2", "2.0 tok/s"))
        self.assertEqual(history_labels(peak["read"])[0], "Last 60 of 61")

    def test_held_repeated_old_and_idle_values_do_not_count(self):
        sample = self.feed(1)
        idle = IdleDisplay()
        idle.apply(1, sample)
        self.history.observe(sample, self.config)
        self.history.observe(idle.apply(7, sample), self.config)
        self.history.observe(empty(), self.config)
        self.feed(0.5, 15000, 720)
        self.assertEqual(self.history.snapshot("peak")["read"]["rates"], (900,))
        self.feed(2)
        self.assertEqual(self.history.snapshot("average")["write"]["rates"], (60, 60))

    def test_long_gap_keeps_a_dated_interval_until_completion_or_expiry(self):
        idle = IdleDisplay()
        sample = observation(None, .02, "ollama", "slow", "Runner", 10)
        sample["write"].update(live=True, requests=0)
        idle.apply(10, sample)
        held = idle.apply(61, sample)
        self.assertEqual(held["write"]["rate"], .02)
        self.assertEqual(held["write"]["kind"], "Last interval")
        self.assertEqual(held["write"]["updated_at"], 10)
        self.assertFalse(held["idle_zeroed"])
        self.assertNotEqual(sample["write"]["kind"], "Last interval")
        self.history.observe(held, {"backend": "ollama"})
        self.assertFalse(self.history.sources)
        self.assertTrue(idle.apply(130, sample)["write"]["idle_zeroed"])
        final = observation(6.01, 1.38, "ollama", "slow", "Runner", 131)
        self.assertEqual(idle.apply(131, final)["write"]["rate"], 1.38)
        self.assertEqual(idle.apply(136, final)["write"]["rate"], 0)

    def test_independent_phases_and_missing_data(self):
        sample = self.feed(1, None, 42)
        self.assertIsNone(self.history.snapshot("peak")["read"]["summary"])
        sample["read"].update(rate=123, new=False, updated_at=2)
        self.history.observe(sample, self.config)
        sample["write"].update(rate=0, updated_at=3)
        self.history.observe(sample, self.config)
        result = self.history.snapshot("average")
        self.assertEqual(result["read"]["rates"], (123,))
        self.assertEqual(result["write"]["summary"], 21)

    def test_initial_run_average_invalid_and_missing_time_are_skipped(self):
        sample = observation(300, 50, "llama.cpp", "A", "Run average", 1)
        self.history.observe(sample, self.config)
        for rate, stamp in ((0, None), (math.inf, 2), (math.nan, 3), (-1, 4), (8, math.nan)):
            sample["read"].update(rate=rate, updated_at=stamp, kind="Native")
            self.history.observe(sample, self.config)
        self.assertEqual(self.history.snapshot("peak")["read"]["count"], 0)
        self.assertEqual(self.history.snapshot("peak")["write"]["count"], 0)

    def test_separate_models_and_endpoints_and_return_to_previous(self):
        self.feed(1, 90, 12)
        self.feed(2, 300, 80, model="B")
        self.feed(3, 170, 52, upstream="http://localhost:11434")
        self.assertEqual(self.history.snapshot("average")["write"]["summary"], 52)
        self.feed(4, 100, 22)
        self.assertEqual(self.history.snapshot("average")["write"]["summary"], 17)
        self.assertEqual(self.history.snapshot("peak")["read"]["summary"], 100)

    def test_reset_rejects_last_cached_observation(self):
        value = self.feed(1)
        self.history.reset(3)
        self.history.observe(value, self.config)
        self.assertEqual(self.history.snapshot("peak")["read"]["rates"], ())
        self.feed(4, 50, 5)
        self.assertEqual(self.history.snapshot("average")["read"]["summary"], 50)

    def test_studio_switches_between_polls_and_ollama_same_name_stay_separate(self):
        store = EventStore(self.history)
        studio, ollama = "http://localhost:1234", "http://localhost:11434"
        def complete(model, stamp, rate, count=10):
            data = {"type": "llm.prediction.output", "modelIdentifier": model,
                    "stats": {"tokensPerSecond": rate, "predictedTokensCount": count}}
            store.observe(event_timing({"data": data}, studio, stamp))
        def show(model, upstream=studio):
            value = store.sample(model, upstream)
            self.history.observe(value, {"backend": value["engine"]})
            return self.history.snapshot("average")["write"]
        complete("A", 1, 80)
        self.assertEqual(show("")["rates"], (80,))
        complete("B", 2, 20)
        complete("B", 3, 30)
        complete("A", 4, 100)
        self.assertEqual(show("")["summary"], 90)
        self.assertEqual(self.history.snapshot("peak")["write"]["summary"], 100)
        self.assertEqual(show("B")["rates"], (20, 30))
        self.assertEqual(self.history.snapshot("peak")["read"]["rates"], ())
        value = ollama_timing({"model": "A", "done": True, "eval_count": 12,
                               "eval_duration": 1e9}, "ollama", "", 5)
        value["upstream"] = ollama
        store.observe(value)
        self.assertEqual(show("", ollama)["rates"], (12,))
        self.assertEqual(show("A")["rates"], (80, 100))
        complete("B", 6, 0, 1)
        self.assertIsNone(store.sample()["write"]["rate"])
        self.assertEqual(show("")["summary"], 25)
        self.history.reset(7)
        self.assertEqual(show("B")["rates"], ())
        self.assertEqual(show("A")["rates"], ())
        self.assertEqual(show("", ollama)["rates"], ())
        complete("A", 8, 42)
        self.assertEqual(show("")["rates"], (42,))

    def test_same_stamp_switch_back_and_old_listener_cannot_repopulate_history(self):
        store = EventStore(self.history)
        for stamp, name in ((1, "A"), (2, "B"), (2, "A")):
            store.observe(observation(3, 8, "ollama", name, "native", stamp, upstream="local"))
        self.assertEqual(store.sample()["model"], "A")
        prior = store.epoch
        store.clear()
        store.observe(observation(1, 1, "ollama", "stale", "native", 3, upstream="local"), prior)
        self.assertEqual(len(self.history.sources), 2)
        self.assertIsNone(store.sample()["write"]["rate"])

    def test_disconnected_view_hides_previous_graph_and_keeps_switch_back(self):
        self.feed(1, 10, 20)
        self.history.observe(empty(), self.config)
        self.assertEqual(self.history.snapshot("peak")["write"]["rates"], ())
        self.feed(2, 15, 25)
        self.assertEqual(self.history.snapshot("average")["write"]["rates"], (20, 25))

    def test_capture_switch_at_request_start_clears_dials_and_restores_graph(self):
        store = EventStore(self.history)
        config = {"backend": "auto"}
        for model, stamp in (("A", 1), ("B", 2)):
            store.observe(observation(100, 10 * stamp, "ollama", model, "native", stamp, upstream="local"))
        self.history.observe(store.sample(), config)
        self.assertEqual(self.history.snapshot("peak")["write"]["rates"], (20,))
        key = store.begin("ollama", "A", "local")
        sample = store.sample(upstream="local")
        self.assertEqual((sample["model"], sample["active"]), ("A", 1))
        self.assertIsNone(sample["write"]["rate"])
        self.assertIsNone(sample["read"]["rate"])
        self.assertEqual(store.sample("B", "local")["write"]["rate"], 20)
        self.history.observe(sample, config)
        self.assertEqual(self.history.snapshot("peak")["write"]["rates"], (10,))
        store.observe(observation(200, 30, "ollama", "A", "native", 3, upstream="local"))
        store.finish(key)
        self.history.observe(store.sample(), config)
        self.assertEqual(self.history.snapshot("average")["write"]["summary"], 20)

    def test_captured_windows_scroll_and_summaries_remain_per_model(self):
        store = EventStore(self.history)
        for i in range(1, 66):
            for name, factor in (("A", 1), ("B", 10)):
                store.observe(observation(10 * i, factor * (66 - i), "ollama", name, "native",
                                          i, upstream="local"))
        for name, factor in (("A", 1), ("B", 10)):
            self.history.observe(store.sample(name, "local"), {"backend": "auto"})
            record = self.history.snapshot("peak")["write"]
            self.assertEqual(record["count"], 65)
            self.assertEqual(record["rates"], tuple(factor * n for n in range(60, 0, -1)))
            self.assertEqual(record["summary"], 65 * factor)
            self.assertEqual(self.history.snapshot("average")["write"]["summary"], 33 * factor)

    def test_graph_empty_zero_single_and_both_ends(self):
        self.assertEqual(graph_points([], 10, 20, 60, 40), [])
        self.assertEqual(graph_points([0], 10, 20, 60, 40), [(70, 60)])
        self.assertEqual(graph_points([2, 1, 0], 10, 20, 60, 40), [(10, 20), (40, 40), (70, 60)])

    def test_existing_settings_upgrade_and_summary_preference_survives_relaunch(self):
        with tempfile.TemporaryDirectory() as folder, patch("token_speedometer.config.data_dir", return_value=Path(folder)):
            original = {"backend": "ollama", "upstream": "http://127.0.0.1:11434",
                        "automatic_setup": False, "appearance": "dark", "x": 147, "y": 51}
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            settings = load_config()
            self.assertEqual(settings["summary_mode"], "peak")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)
            save_config({**settings, "summary_mode": "average"})
            restored = load_config()
            self.assertEqual(restored["summary_mode"], "average")
            self.assertEqual({k: restored[k] for k in original}, original)
            self.assertNotIn("history", restored)

    def test_saved_preference_is_numeric_history_free(self):
        with tempfile.TemporaryDirectory() as folder, patch("token_speedometer.config.data_dir", return_value=Path(folder)):
            self.assertEqual(load_config()["summary_mode"], "peak")
            with self.assertRaises(ValueError):
                validate_config({"summary_mode": "undefined"})
            controller = Controller(load_config())
            try:
                controller.history = self.history
                self.feed(1, 600)
                self.feed(2, 800)
                self.assertNotIn("history", controller.snapshot())
                self.assertEqual(controller.snapshot(include_history=True)["history"]["read"]["summary"], 800)
                controller.update_view_settings(summary_mode="average")
                save_config(controller.get_config())
                self.assertEqual(load_config()["summary_mode"], "average")
                self.assertNotIn("history", load_config())
                self.assertEqual(controller.snapshot(include_history=True)["history"]["read"]["summary"], 700)
                self.assertEqual(controller.revision, 0)
                controller.reset_history()
                self.assertIsNone(controller.snapshot(include_history=True)["history"]["read"]["summary"])
                self.assertEqual(load_config()["summary_mode"], "average")
            finally:
                controller.close()
