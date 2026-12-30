"""Numeric session summaries for the two dials. Nothing here is persisted."""
from collections import OrderedDict, deque
from math import isfinite
from threading import Lock

WINDOW = 60
MODES = ("peak", "average")


class RateSeries:
    def __init__(self):
        self.recent = deque(maxlen=WINDOW)
        self.count = 0
        self.peak = self.average = None
        self.last_stamp = None

    def observe(self, item):
        rate, stamp = item.get("rate"), item.get("updated_at")
        # A native log can deliver both phases together with only the last
        # phase marked new. Each phase's measurement timestamp is authoritative.
        if (stamp is None or rate is None or item.get("idle_zeroed") or item.get("live")
                or item.get("kind") == "Run average"
                or not isfinite(stamp) or not isfinite(rate) or rate < 0
                or (self.last_stamp is not None and stamp <= self.last_stamp)):
            return
        self.last_stamp = stamp
        self.recent.append(rate)
        self.count += 1
        if self.count == 1:
            self.peak = self.average = rate
        else:
            self.peak = max(self.peak, rate)
            self.average += (rate - self.average) / self.count

    def snapshot(self, mode):
        return {"rates": tuple(self.recent), "count": self.count,
                "summary": self.peak if mode == "peak" else self.average}


class SessionHistory:
    """Keep the most recently monitored sources separate, including in Auto."""
    def __init__(self):
        self.lock = Lock()
        self.sources = OrderedDict()
        self.current = None
        self.reset_at = None

    def reset(self, now):
        with self.lock:
            self.sources.clear()
            self.current = None
            self.reset_at = now

    def deselect(self):
        with self.lock:
            self.current = None

    def observe(self, sample, config):
        with self.lock:
            self.current = self._record(sample, config)

    def record(self, sample):
        """Capture threads can append readings without selecting a different graph."""
        with self.lock:
            self._record(sample, {})

    def _record(self, sample, config):
        if not sample.get("online") or sample.get("model_attribution") == "unconfirmed":
            return None
        backend = sample.get("backend") or config.get("backend")
        if not backend or backend == "auto":
            backend = sample.get("engine")
        source = (backend, sample.get("upstream") or config.get("upstream"), sample.get("model"))
        if source[0] in ("ollama", "lmstudio") and not source[2]:
            return None
        if source not in self.sources:
            if not any(sample[key].get("rate") is not None and not sample[key].get("live") for key in ("read", "write")):
                return None
            # Same bound as automatic engine discovery.
            if len(self.sources) >= 24:
                self.sources.popitem(last=False)
            self.sources[source] = {key: RateSeries() for key in ("read", "write")}
        self.sources.move_to_end(source)
        current = self.sources[source]
        for key, series in current.items():
            item = sample[key]
            if self.reset_at is None or (item.get("updated_at") or 0) > self.reset_at:
                series.observe(item)
        return current

    def snapshot(self, mode):
        with self.lock:
            current = self.current or {}
            return {key: current[key].snapshot(mode) if key in current else
                    {"rates": (), "count": 0, "summary": None} for key in ("read", "write")}


def graph_points(rates, x, y, width, height):
    """Oldest to newest, zero at the baseline, independent scale per dial."""
    ceiling = max(rates, default=0) or 1
    step = width / max(1, len(rates) - 1)
    return [(x + width - (len(rates) - 1 - i) * step, y + height * (1 - rate / ceiling))
            for i, rate in enumerate(rates)]
