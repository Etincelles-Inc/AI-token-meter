"""Normalize engine-native timing; never infer token counts from text."""
import json
import math
import re
import time
import urllib.request
import urllib.error
from .config import auth_headers
from .vllm_core import parse_metrics, PrefillMeter, DecodeMeter
from .registry import engines, get_engine, response_parsers
from .capabilities import reported

def finite(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) and value >= 0 else None

def ratio(tokens, seconds):
    tokens, seconds = finite(tokens), finite(seconds)
    return tokens / seconds if tokens is not None and seconds and seconds > 0 else None

def observation(read, write, engine, model, basis, now, **extra):
    def item(rate):
        return {"rate": finite(rate), "kind": basis, "new": rate is not None,
                "updated_at": now, "requests": 1}
    return {"read": item(read), "write": item(write), "engine": engine, "model": model or "",
            "online": True, "message": "", "observed_at": now, **extra}

def ollama_timing(payload, engine, model, now):
    model = payload.get("model") or model or ""
    if not payload.get("done") or not ("eval_duration" in payload or "prompt_eval_duration" in payload):
        return None
    read = ratio(payload.get("prompt_eval_count"), (finite(payload.get("prompt_eval_duration")) or 0) / 1e9)
    write = ratio(payload.get("eval_count"), (finite(payload.get("eval_duration")) or 0) / 1e9)
    def has_fields(*keys):
        return all(finite(payload.get(key)) is not None for key in keys)
    capabilities = reported("Ollama native response", has_fields("prompt_eval_count", "prompt_eval_duration"),
                            has_fields("eval_count", "eval_duration"))
    return observation(read, write, "ollama", model, "Ollama native / last request", now,
                       capabilities=capabilities)

def llamacpp_timing(payload, engine, model, now):
    model = payload.get("model") or model or ""
    timings = payload.get("timings")
    if not isinstance(timings, dict):
        return None
    read = finite(timings.get("prompt_per_second"))
    if read is None:
        read = ratio(timings.get("prompt_n"), (finite(timings.get("prompt_ms")) or 0) / 1000)
    write = finite(timings.get("predicted_per_second"))
    if write is None:
        write = ratio(timings.get("predicted_n"), (finite(timings.get("predicted_ms")) or 0) / 1000)
    if read is not None or write is not None:
        return observation(read, write, "llamacpp", model, "llama.cpp native timing", now,
                           capabilities=reported("llama.cpp native response", read is not None, write is not None))
    return None

def native_timing(payload, engine, model, now):
    model = payload.get("model") or model or ""
    native = payload.get("token_speedometer")
    if not isinstance(native, dict):
        return None
    read = ratio(native.get("uncached_prompt_tokens"), native.get("prefill_seconds"))
    count = finite(native.get("output_tokens"))
    write = ratio(max(0, count - 1) if count is not None else None, native.get("decode_seconds"))
    if read is not None or write is not None:
        return observation(read, write, engine or "native", model, "Engine timing hook", now,
                           capabilities=reported("Engine timing hook", read is not None, write is not None))
    return None

def lmstudio_timing(payload, engine, model, now):
    """Use native final generation speed. TTFT is not isolated prefill time."""
    if engine != "lmstudio":
        return None
    if payload.get("type") == "chat.end":
        payload = payload.get("result")
        if not isinstance(payload, dict):
            return None
    stats = payload.get("stats")
    actual_model = payload.get("model_instance_id") or payload.get("model")
    if not isinstance(stats, dict) or not isinstance(actual_model, str) or not actual_model:
        return None
    speed = stats.get("tokens_per_second")
    try:
        write = finite(speed) if isinstance(speed, (int, float)) and not isinstance(speed, bool) else None
    except OverflowError:
        write = None
    value = observation(None, write, "lmstudio", model or actual_model,
                        "LM Studio native / last request", now,
                        capabilities=reported("LM Studio native response", False, write is not None))
    value["read"]["kind"] = "Native prefill timing unavailable"
    value["message"] = "Write updates at request completion. LM Studio does not expose isolated native prefill timing."
    return value


def lmstudio_models(config, timeout=3):
    """Probe native v1, then v0 only when the newer endpoint is absent."""
    for version in (1, 0):
        try:
            value = json.loads(fetch(config["upstream"] + f"/api/v{version}/models", config, timeout=timeout))
        except urllib.error.HTTPError as exc:
            if version == 1 and exc.code in (404, 405):
                exc.close()
                continue
            raise
        if not isinstance(value, dict):
            raise ValueError("LM Studio returned an invalid native model catalogue.")
        entries = value.get("models" if version else "data")
        if not isinstance(entries, list):
            raise ValueError("LM Studio native model catalogue unavailable; check the server URL.")
        result = []
        for item in entries:
            if not isinstance(item, dict):
                raise ValueError("Invalid LM Studio model entry.")
            if version:
                name = item.get("key")
                if (not isinstance(name, str) or not name or
                        item.get("type") not in ("llm", "embedding", "decision") or
                        not isinstance(item.get("loaded_instances"), list)):
                    raise ValueError("Unrecognized LM Studio v1 model catalogue.")
                if item["type"] == "llm":
                    result.append(name)
                    result.extend(instance["id"] for instance in item["loaded_instances"]
                                  if isinstance(instance, dict) and isinstance(instance.get("id"), str) and instance["id"])
            else:
                name = item.get("id")
                if (not isinstance(name, str) or not name or
                        item.get("type") not in ("llm", "vlm", "embeddings") or
                        item.get("state") not in ("loaded", "not-loaded") or
                        item.get("compatibility_type") not in ("gguf", "mlx")):
                    raise ValueError("Unrecognized LM Studio v0 model catalogue.")
                if item["type"] in ("llm", "vlm"):
                    result.append(name)
        return list(dict.fromkeys(result))
    raise ValueError("LM Studio native API unavailable; enable its local server.")


def response_timing(payload, engine, model, now):
    """Recognize registered native formats; ordinary usage counts are insufficient."""
    if not isinstance(payload, dict):
        return None
    for parse in response_parsers():
        value = parse(payload, engine, model, now)
        if value is not None:
            return value
    return None

def series(text):
    pattern = re.compile(r'^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([^\s]+)')
    labels = re.compile(r'(\w+)="((?:\\.|[^"\\])*)"')
    result = []
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            try:
                value = finite(match[3])
                tag = {k: json.loads('"' + v + '"') for k, v in labels.findall(match[2] or "")}
                if value is not None:
                    result.append((match[1], tag, value))
            except (ValueError, json.JSONDecodeError):
                continue
    return result

def fetch(url, config, timeout=3):
    request = urllib.request.Request(url, headers={"Accept": "application/json, text/plain", **auth_headers(config)})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(4_000_000).decode("utf-8")

def models(config, backend=None):
    backend = backend or config["backend"]
    if backend == "auto":
        config = detect(config)
        backend = config["backend"]
    spec = get_engine(backend)
    if spec.models_loader:
        return globals()[spec.models_loader](config)
    value = json.loads(fetch(config["upstream"] + spec.models_path, config))
    return [item[spec.model_id] for item in value.get(spec.models_collection, [])]

def detect(config):
    if config["backend"] != "auto":
        return dict(config)
    bases = [config["upstream"]]
    if config["upstream"] == "http://127.0.0.1:8000":
        bases += ["http://127.0.0.1:11434", "http://127.0.0.1:8080", "http://127.0.0.1:1234"]
    for base in bases:
        candidate = {**config, "upstream": base}
        try:
            parsed = series(fetch(base + "/metrics", candidate, timeout=1))
            for spec in engines():
                if spec.metrics_prefix and any(n.startswith(spec.metrics_prefix) for n, _, _ in parsed):
                    return {**candidate, "backend": spec.key}
        except (OSError, ValueError):
            pass
        for spec in engines():
            if spec.has_health_check:
                try:
                    if spec.models_loader:
                        spec.check_health(candidate, timeout=1)
                    else:
                        value = json.loads(fetch(base + spec.health_path, candidate, timeout=1))
                        if not isinstance(value, dict) or "version" not in value:
                            continue
                    return {**candidate, "backend": spec.key}
                except (OSError, ValueError):
                    pass
    raise RuntimeError("No supported engine found. Choose Engine / model.")

class VllmMetricsAdapter:
    def __init__(self):
        self.read_meter = PrefillMeter()
        self.write_meter = DecodeMeter()
    def sample(self, text, config, now):
        model = config.get("model") or None
        rows = series(text)
        choices = sorted({labels["model_name"] for name, labels, _ in rows if name.startswith("vllm:") and "model_name" in labels})
        selected = model or (choices[0] if len(choices) == 1 else None)
        metrics = parse_metrics(text, selected)
        self.read_meter.update(now, metrics)
        self.write_meter.update(now, metrics)
        def present(*names):
            return all(getattr(metrics, name) is not None for name in names)
        read = present("prefill_tokens", "prefill_seconds", "prefill_count", "prefill_time_count")
        completed = present("decode_tokens", "decode_count", "decode_seconds", "decode_time_count")
        live = present("generated", "first_token_count", "inter_token_seconds", "inter_token_count")
        return {"read": self.read_meter.snapshot(), "write": self.write_meter.snapshot(),
                "engine": "vLLM", "model": selected or "All models (time-weighted)",
                "online": True, "active": metrics.active, "queued": metrics.queued,
                "cache": metrics.cache, "message": "",
                "capabilities": reported("vLLM native metrics", read, completed or live, live)}

class LlamaCppMetricsAdapter:
    def __init__(self):
        self.last_llama = None
        self.last_llama_sample = None
    def sample(self, text, config, now):
        model = config.get("model") or None
        values = {}
        for name, labels, value in series(text):
            if model and labels.get("model_name") not in (None, model):
                continue
            values[name] = values.get(name, 0) + value
        keys = ["llamacpp:prompt_tokens_total", "llamacpp:prompt_seconds_total",
                "llamacpp:tokens_predicted_total", "llamacpp:tokens_predicted_seconds_total"]
        if not all(k in values for k in keys):
            raise ValueError("llama.cpp timing metrics unavailable; enable --metrics or use the capture proxy.")
        current = tuple(values[k] for k in keys)
        reset = self.last_llama is None or any(a < b for a, b in zip(current, self.last_llama))
        prior = (0, 0, 0, 0) if reset else self.last_llama
        dt = [a - b for a, b in zip(current, prior)]
        previous = self.last_llama_sample
        read = ratio(dt[0], dt[1]) if dt[1] else (previous["read"]["rate"] if previous else None)
        write = ratio(dt[2], dt[3]) if dt[3] else (previous["write"]["rate"] if previous else None)
        output = observation(read, write, "llama.cpp", model or "Server model",
                             "Run average" if reset else "llama.cpp engine timing", now,
                             active=round(values.get("llamacpp:requests_processing", 0)),
                             queued=round(values.get("llamacpp:requests_deferred", 0)), cache=None,
                             capabilities=reported("llama.cpp native metrics", True, True))
        for key, seconds in [("read", dt[1]), ("write", dt[3])]:
            if not reset and not seconds and previous:
                output[key] = {**previous[key], "new": False}
        self.last_llama, self.last_llama_sample = current, output
        return output

class MetricsAdapter:
    """Compatibility facade; collectors are selected from the bundled registry."""
    def __init__(self):
        self.selection, self.collector = None, None
    def sample(self, text, config, now):
        selection = (config["backend"], config.get("model") or "")
        if selection != self.selection:
            self.collector = get_engine(selection[0]).create_collector()
            self.selection = selection
        return self.collector.sample(text, config, now)

def probe_connection(config):
    """Read-only diagnostic. Never starts a proxy or submits inference work."""
    from .state import empty
    resolved = detect(config)
    spec = get_engine(resolved["backend"])
    if spec.collection == "metrics":
        value = spec.create_collector().sample(fetch(resolved["upstream"] + spec.metrics_path, resolved),
                                               resolved, time.monotonic())
    else:
        value = empty("Route a request through the capture URL to verify native response timing.")
        if spec.has_health_check:
            spec.check_health(resolved)
            value["online"] = True
    return resolved, value
