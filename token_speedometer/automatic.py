"""Continuously watch discovered engines without rewriting the user's Auto setting."""
import concurrent.futures
import copy
import threading
import time
import urllib.error
from .adapters import MetricsAdapter, fetch, models, probe_engine, series
from .discovery import discover
from .registry import get_engine
from .state import empty

class AutoMonitor:
    def __init__(self, store):
        self.store = store
        self.lock = threading.RLock()
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="auto-discovery")
        self.future = None
        self.stopping = threading.Event()
        self.signature = None
        self.connections = {}
        self.selected = None
        self.next_discovery = 0
        self.config = {}

    def reset(self):
        with self.lock:
            self.signature = None
            self.connections = {}
            self.selected = None
            self.next_discovery = 0

    def close(self):
        self.stopping.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def sample(self, config, now=None):
        now = time.monotonic() if now is None else now
        signature = tuple(config.get(k) for k in ("upstream", "model", "auth_env", "proxy_port"))
        with self.lock:
            if signature != self.signature:
                self.connections = {}
                self.selected = None
                self.next_discovery = 0
                self.signature = signature
            self.config = dict(config)
            if self.future is not None and self.future.done():
                job_signature, future = self.future_signature, self.future
                self.future = None
                try:
                    results = future.result()
                except Exception:
                    results = []
                if job_signature == signature:
                    self._merge(results)
                    self.next_discovery = now + 8
            if self.future is None and now >= self.next_discovery:
                self.future_signature = signature
                # Reading /metrics resets llama.cpp's throughput gauges. Only
                # the active collector should consume them during rediscovery.
                monitored = {url for (backend, url), record in self.connections.items()
                             if backend == "llamacpp" and record["value"].get("online")
                             and not record["config"].get("_metrics_disabled")}

                from .package_identity import is_store_install
                attach_early = config.get("automatic_setup") is True and (self.store.native_only or is_store_install())

                def probe(candidate, timeout):
                    if candidate["upstream"] in monitored:
                        result = {**candidate, "backend": "llamacpp"}
                        try:
                            result["_models"] = models(result)
                        except (OSError, ValueError, KeyError, TypeError):
                            result["_models"] = []
                        return result
                    result = probe_engine(candidate, timeout)
                    # Log tails and event streams cannot replay requests made while
                    # unrelated endpoints are still being checked. Attach on the next poll.
                    if attach_early and result and result["backend"] in ("ollama", "lmstudio"):
                        with self.lock:
                            if (not self.stopping.is_set() and self.signature == signature
                                    and self.config.get("automatic_setup") is True
                                    and len(self.connections) < 24
                                    and (result["backend"], result["upstream"]) not in self.connections):
                                self._merge([result], partial=True)
                    return result

                self.future = self.pool.submit(discover, dict(config), probe, self.stopping)
            records = list(self.connections.values())
        for record in records:
            self._sample_record(record, now)
        with self.lock:
            healthy = [r for r in records if r["value"].get("online")]
            busy = [r for r in healthy if r["value"].get("active", 0) or r["value"].get("queued", 0)]
            recent = [r for r in healthy if now - r["activity"] < 5]
            chosen = max(busy or recent, key=lambda r: r["activity"], default=None)
            if chosen is None:
                chosen = next((r for r in healthy if r["key"] == self.selected), None)
            if chosen is None and healthy:
                chosen = next((r for r in healthy if get_engine(r["config"]["backend"]).collection == "metrics"), healthy[0])
            if chosen is None:
                value = empty("Looking for local AI servers. Start a supported server; detection will retry automatically.")
            else:
                self.selected = chosen["key"]
                value = copy.deepcopy(chosen["value"])
                value["upstream"] = chosen["config"]["upstream"]
                value["backend"] = chosen["config"]["backend"]
                count = len(healthy)
                if count > 1:
                    value["message"] = f"Watching {count} engines; showing latest activity. " + value.get("message", "")
            value["connections"] = [self._public(r) for r in records]
            return value

    def _merge(self, results, *, partial=False):
        found = set()
        for config in results[:24]:
            key = (config["backend"], config["upstream"])
            found.add(key)
            if key in self.connections:
                self.connections[key]["config"] = config
                continue
            self.connections[key] = {"key": key, "config": config, "collector": MetricsAdapter(),
                "value": empty(), "activity": float("-inf"), "observed": None, "counts": {}, "model": "",
                "health_at": float("-inf"), "sampled": False, "misses": 0}
        if partial:
            return  # Only a finished discovery pass can count missed connections.
        for key in list(self.connections):
            record = self.connections[key]
            if key not in found and not record["value"].get("active"):
                record["misses"] += 1
                if record["misses"] >= 2:
                    del self.connections[key]
            elif key in found:
                record["misses"] = 0

    def _sample_record(self, record, now):
        from .package_identity import is_store_install
        config = dict(record["config"])
        spec = get_engine(config["backend"])
        try:
            if spec.collection == "metrics" and config.get("_metrics_disabled"):
                if now-record["health_at"]>=5:
                    fetch(config["upstream"]+"/props",config,timeout=.7)
                    record["health_at"]=now
                value=empty("Native metrics are disabled. Start llama.cpp with --metrics to provide timing."
                            if self.store.native_only or is_store_install() else
                            "Native metrics are disabled. Supported startup shortcuts can be configured in Automatic setup; changes take effect at the next engine start.")
                value.update(engine=spec.name,online=True,model=next(iter(config.get("_models",[])),"Server model"))
                record["value"]=value
                return
            if spec.collection == "metrics":
                text = fetch(config["upstream"] + spec.metrics_path, config, timeout=0.7)
                if not config.get("model"):
                    if config["backend"] == "vllm":
                        rows = series(text)
                        counts = {labels["model_name"]: value for name, labels, value in rows
                                  if name == "vllm:generation_tokens_total" and "model_name" in labels}
                        busy = [labels["model_name"] for name, labels, value in rows
                                if name == "vllm:num_requests_running" and value > 0 and "model_name" in labels]
                        changed = [m for m, n in counts.items() if m in record["counts"] and n > record["counts"][m]]
                        record["counts"] = counts
                        model = next(iter(busy or changed), record["model"])
                        if model not in counts:
                            model = next(iter(counts), "")
                        config["model"] = record["model"] = model
                    elif len(config.get("_models", [])) == 1:
                        config["model"] = config["_models"][0]
                value = record["collector"].sample(text, config, now)
            else:
                if now - record["health_at"] >= 5:
                    try:
                        spec.check_health(config, timeout=0.7)
                    except OSError as error:
                        # LM Studio can briefly return HTTP 500 ("Model does not exist")
                        # while loading a model. Keep the existing feed through that
                        # switch and retry next poll without advancing health_at.
                        busy = isinstance(getattr(error, "reason", error), TimeoutError)
                        if isinstance(error, urllib.error.HTTPError):
                            error.close()
                            busy = config["backend"] == "lmstudio" and error.code == 500
                        if not (busy
                                and self.config.get("automatic_setup") is True
                                and record["value"].get("online")
                                and now - record["health_at"] < 12
                                and (config["backend"] == "lmstudio" or
                                     (config["backend"] == "ollama" and (self.store.native_only or is_store_install())))):
                            raise
                    else:
                        record["health_at"] = now
                value = self.store.sample(config.get("model", ""), config["upstream"])
                value["engine"] = value.get("engine") or spec.name
                # An installed catalogue entry does not identify the model in use.
                if not value.get("model"):
                    if config["backend"] in ("ollama", "lmstudio"):
                        value["model"] = config.get("model") or "Waiting for model activity"
                        value["model_attribution"] = "unconfirmed"
                    else:
                        value["model"] = config.get("model") or (
                            config["_models"][0] if len(config.get("_models", [])) == 1 else "Automatic selection")
                value["online"] = True
                if ((self.store.native_only or is_store_install()) and not value.get("active") and value.get("observed_at") is None
                        and all(value[k].get("rate") is None for k in ("read","write"))):
                    if self.config.get("automatic_setup") is True:
                        value["message"] = "Waiting for native timing. Check the feed in Connection details, then send a new request."
                    else:
                        value["message"] = "Waiting for supported native timing. Enable Automatic setup to attach available event/log feeds; no AI client changes are required."
            observed = tuple(value.get(k, {}).get("updated_at") for k in ("read", "write"))
            changed = record["sampled"] and observed != record["observed"] and any(
                value.get(k, {}).get("new") and value.get(k, {}).get("kind") != "Run average"
                for k in ("read", "write"))
            if value.get("active", 0) or value.get("queued", 0):
                record["activity"] = now
            elif spec.collection == "capture" and value.get("observed_at") is not None:
                # A completed request can lack a decode interval. Order events by
                # receipt time even when two feeds update between the same polls.
                record["activity"] = max(record["activity"], value["observed_at"])
            elif changed:
                record["activity"] = now
            record["observed"] = observed
            record["sampled"] = True
            record["value"] = value
        except Exception:
            record["value"] = empty("Engine unavailable; automatic discovery is retrying.")

    def route(self, path=None, model=""):
        with self.lock:
            records = [r for r in self.connections.values() if r["value"].get("online")]
            if path:
                if path.startswith(("/api/chat", "/api/generate", "/api/tags", "/api/version")):
                    records = [r for r in records if r["config"]["backend"] == "ollama"]
                elif path.startswith(("/api/v0/", "/api/v1/")):
                    records = [r for r in records if r["config"]["backend"] == "lmstudio"]
                if model:
                    matches = [r for r in records if model in r["config"].get("_models", [])]
                    if matches:
                        records = matches
            chosen = next((r for r in records if r["key"] == self.selected), None)
            if chosen is None and len(records) == 1:
                chosen = records[0]
            if chosen is None:
                if path:
                    raise RuntimeError("No unambiguous discovered engine for this request.")
                return dict(self.config)
            return dict(chosen["config"])

    @staticmethod
    def _public(record):
        value = record["value"]
        return {"engine": get_engine(record["config"]["backend"]).name,
                "upstream": record["config"]["upstream"], "model": value.get("model", ""),
                "online": bool(value.get("online")), "active": value.get("active", 0),
                "read": copy.deepcopy(value.get("read", {})), "write": copy.deepcopy(value.get("write", {})),
                "message": value.get("message", "")}

    def report(self):
        with self.lock:
            values = [self._public(r) for r in self.connections.values()]
        lines = ["Automatic local engine discovery", ""]
        for value in values:
            lines += [value["engine"] + " - " + value["upstream"],
                      "Model: " + (value["model"] or "Waiting for inference"),
                      "Connected" if value["online"] else "Unavailable"]
            if value["message"]:
                lines.append(value["message"])
            lines.append("")
        return "\n".join(lines) if values else "Looking for supported local AI servers. No manual engine, model or port selection is required."
