import copy
import threading
import time

def empty(message="Waiting for engine timing"):
    item = {"rate": None, "kind": "Unavailable", "new": False, "updated_at": None, "requests": 0}
    return {"read": dict(item), "write": dict(item), "engine": "", "model": "",
            "online": False, "active": 0, "queued": 0, "cache": None, "message": message}

class EventStore:
    """Only numeric timing and model identifiers are retained. No request bodies."""
    def __init__(self, history=None, *, native_only=False):
        self.lock = threading.Lock()
        self.history = history
        self.native_only = native_only
        self.events = {}
        self.active = {}
        self.latest = None
        self.epoch = 0
    def begin(self, engine, model, upstream=""):
        with self.lock:
            key = (engine, model or "", upstream)
            self.active[key] = self.active.get(key, 0) + 1
            self.latest = key
        return key
    def finish(self, key):
        with self.lock:
            self.active[key] = max(0, self.active.get(key, 0) - 1)
    def clear(self):
        with self.lock:
            self.events.clear()
            self.active.clear()
            self.latest = None
            self.epoch += 1
    def observe(self, value, epoch=None):
        with self.lock:
            if epoch is not None and epoch != self.epoch:
                return
            key = (value["engine"], value.get("model") or "", value.get("upstream", ""))
            # A -> B -> A may finish between UI polls. Record every completion
            # without changing which source the controller is displaying.
            if self.history is not None and key[0] in ("ollama", "lmstudio") and key[2]:
                self.history.record(value)
            self.events[key] = copy.deepcopy(value)
            self.latest = key
            while len(self.events) > 64:
                oldest = min(self.events, key=lambda k: self.events[k].get("observed_at", 0))
                del self.events[oldest]
    def sample(self, model="", upstream=""):
        with self.lock:
            candidates = [(k, v) for k, v in self.events.items()
                          if (not model or k[1] == model) and (not upstream or k[2] == upstream)]
            selected = max(candidates, key=lambda pair: (pair[1].get("observed_at", 0), pair[0] == self.latest),
                           default=None)
            running = [key for key, count in self.active.items() if count and key[1]
                       and key[0] in ("ollama", "lmstudio") and (not model or key[1] == model)
                       and (not upstream or key[2] == upstream)]
            if len(running) == 1 and (not selected or selected[0] != running[0]):
                # A known request can switch graphs before the response has a speed.
                engine, name, base = running[0]
                value = empty("Request running. Waiting for native response timing.")
                value.update(engine=engine, model=name, upstream=base, online=True)
            elif selected:
                value = copy.deepcopy(selected[1])
            else:
                from .package_identity import is_store_install
                value = empty("Waiting for native timing. Check Automatic setup and Connection details, then send a new request."
                              if self.native_only or is_store_install() else "Route requests through the local capture proxy to receive native timings.")
            value["active"] = sum(n for (_, m, source), n in self.active.items()
                                  if (not model or m == model) and (not upstream or source == upstream))
            value["queued"] = 0
            if value["active"] and not selected:
                value["message"] = "Request running; waiting for native response timing."
            return value
