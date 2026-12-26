import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from token_speedometer.adapters import observation
from token_speedometer.config import load_config, save_config, validate_config
from token_speedometer.controller import Controller
from token_speedometer.gui import history_labels
from token_speedometer.idle_display import IdleDisplay
from token_speedometer.session import SessionHistory, graph_points
from token_speedometer.state import empty


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.history = SessionHistory()
        self.config = {"backend": "llamacpp", "upstream": "http://localhost:8000"}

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
