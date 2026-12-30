import copy
import threading
import time
from .adapters import detect, fetch
from .registry import get_engine
from .capabilities import build_report
from .state import EventStore, empty
from .session import SessionHistory
from .automatic import AutoMonitor
from .auto_setup import AutomaticSetup

class Controller:
    def __init__(self, config, *, native_only=False):
        self.lock = threading.Lock()
        self.config = dict(config)
        self.value = empty()
        self.history = SessionHistory()
        self.store = EventStore(self.history, native_only=native_only)
        self.automatic = AutoMonitor(self.store)
        self.setup = AutomaticSetup(self.store)
        self.setup.recover()
        self.stopped = threading.Event()
        self.revision = 0
        self.thread = threading.Thread(target=self.poll, daemon=True, name="engine-metrics")
    def get_config(self):
        with self.lock: return dict(self.config)
    def configure(self, config):
        with self.lock:
            self.config = dict(config)
            self.setup.reset()
            self.store.clear()
            self.automatic.reset()
            self.revision += 1
            self.history.deselect()
            self.value = empty()
    def update_view_settings(self, **settings):
        if not set(settings).issubset({"appearance", "summary_mode", "always_on_top", "x", "y"}):
            raise ValueError("Only view settings can be updated without resetting timing.")
        with self.lock:
            self.config.update(settings)
    def snapshot(self, *, include_history=False):
        with self.lock:
            result = copy.deepcopy(self.value)
            if include_history:
                mode = self.config.get("summary_mode", "peak")
                result["summary_mode"] = mode
                result["history"] = self.history.snapshot(mode)
            return result
    def reset_history(self):
        with self.lock:
            self.history.reset(time.monotonic())
    def capability_report(self):
        with self.lock:
            config = self.automatic.route() if self.config['backend'] == 'auto' else self.config
            return build_report(config, self.value)
    def get_connection_config(self):
        config = self.get_config()
        return self.automatic.route() if config['backend'] == 'auto' else config
    def route_request(self, path, model):
        config = self.get_config()
        return self.automatic.route(path, model) if config['backend'] == 'auto' else config
    def connections_report(self):
        if self.get_config()['backend'] == 'auto':
            return self.automatic.report()
        config = self.get_config()
        return 'Manual connection: ' + config['backend'] + ' - ' + config['upstream']
    def start(self): self.thread.start()
    def close(self):
        self.stopped.set()
        self.automatic.close()
        self.setup.close()
    def poll(self):
        seen, adapter, resolved = -1, None, None
        health_at = 0
        while not self.stopped.is_set():
            with self.lock:
                revision, config = self.revision, dict(self.config)
            try:
                if config['backend'] == 'auto':
                    value = self.automatic.sample(config)
                    self.setup.tick(config, value.get("connections", []), time.monotonic())
                    with self.lock:
                        if revision == self.revision:
                            self.history.observe(value, config)
                            self.value = value
                    self.stopped.wait(1)
                    continue
                if revision != seen:
                    resolved = detect(config)
                    spec = get_engine(resolved["backend"])
                    adapter, seen = (spec.create_collector() if spec.collection == "metrics" else None), revision
                    health_at = 0
                    with self.lock:
                        if revision == self.revision:
                            # Resolve auto-detection for the capture proxy as well.
                            self.config.update(backend=resolved["backend"], upstream=resolved["upstream"])
                backend = resolved["backend"]
                if spec.collection == "metrics":
                    value = adapter.sample(fetch(resolved["upstream"] + spec.metrics_path, resolved), resolved, time.monotonic())
                else:
                    if spec.has_health_check and time.monotonic() - health_at > 5:
                        spec.check_health(resolved)
                        health_at = time.monotonic()
                    value = self.store.sample(resolved.get("model", ""), resolved["upstream"])
                    value["engine"] = value.get("engine") or backend
                    value["model"] = value.get("model") or resolved.get("model", "")
                    value["online"] = spec.has_health_check or value["online"] or value["active"] > 0
                self.setup.tick(config, [{"engine": spec.name, "upstream": resolved["upstream"], "online": value.get("online")}], time.monotonic())
                with self.lock:
                    if revision == self.revision:
                        self.history.observe(value, resolved)
                        self.value = value
            except Exception as exc:
                with self.lock:
                    if revision == self.revision:
                        self.history.deselect()
                        self.value = empty(str(exc))
                if resolved is None:
                    seen = -1
            self.stopped.wait(1)
