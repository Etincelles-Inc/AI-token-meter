"""Numeric session summaries for the two dials. Nothing here is persisted."""
from collections import OrderedDict, deque
from math import isfinite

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
        if (stamp is None or rate is None or item.get("idle_zeroed")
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
        self.sources = OrderedDict()
        self.current = None
        self.reset_at = None

    def reset(self, now):
        self.sources.clear()
        self.current = None
        self.reset_at = now

    def observe(self, sample, config):
        if not sample.get("online"):
            return
        source = (sample.get("backend") or config.get("backend") or sample.get("engine"),
                  sample.get("upstream") or config.get("upstream"), sample.get("model"))
        if source not in self.sources:
            # Same bound as automatic engine discovery.
            if len(self.sources) >= 24:
                self.sources.popitem(last=False)
            self.sources[source] = {key: RateSeries() for key in ("read", "write")}
        self.sources.move_to_end(source)
        self.current = self.sources[source]
        for key, series in self.current.items():
            item = sample[key]
            if self.reset_at is None or (item.get("updated_at") or 0) > self.reset_at:
                series.observe(item)

    def snapshot(self, mode):
        current = self.current or {}
        return {key: current[key].snapshot(mode) if key in current else
                {"rates": (), "count": 0, "summary": None} for key in ("read", "write")}


def graph_points(rates, x, y, width, height):
    """Oldest to newest, zero at the baseline, independent scale per dial."""
    ceiling = max(rates, default=0) or 1
    step = width / max(1, len(rates) - 1)
    return [(x + width - (len(rates) - 1 - i) * step, y + height * (1 - rate / ceiling))
            for i, rate in enumerate(rates)]
