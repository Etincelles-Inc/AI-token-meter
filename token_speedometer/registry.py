"""Bundled engine catalogue shared by connection code, settings and diagnostics.

Adding an engine means adding a specification and its collector/parser here.
Only bundled callbacks are resolved; configuration never supplies import paths.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class EngineSpec:
    key: str
    name: str
    metrics_factory: str | None = None
    metrics_prefix: str | None = None
    metrics_path: str = "/metrics"
    models_path: str = "/v1/models"
    models_collection: str = "data"
    model_id: str = "id"
    health_path: str | None = None
    models_loader: str | None = None
    setup_hint: str = ""

    @property
    def collection(self):
        return "metrics" if self.metrics_factory else "capture"

    @property
    def has_health_check(self):
        return bool(self.health_path or self.models_loader)

    def check_health(self, config, timeout=3):
        from . import adapters
        if self.models_loader:
            getattr(adapters, self.models_loader)(config, timeout=timeout)
        elif self.health_path:
            adapters.fetch(config["upstream"] + self.health_path, config, timeout=timeout)

    def create_collector(self):
        if not self.metrics_factory:
            raise ValueError(self.name + " supplies timings through captured responses.")
        from . import adapters
        return getattr(adapters, self.metrics_factory)()

_ENGINES = (
    EngineSpec("vllm", "vLLM", "VllmMetricsAdapter", "vllm:",
               setup_hint="Connect to the server's native timing metrics."),
    EngineSpec("llamacpp", "llama.cpp", "LlamaCppMetricsAdapter", "llamacpp:",
               setup_hint="Enable server metrics; use native capture for response timing."),
    EngineSpec("ollama", "Ollama", models_path="/api/tags", models_collection="models", model_id="name",
               health_path="/api/version", setup_hint="Route native chat/generate requests through the capture URL."),
    EngineSpec("lmstudio", "LM Studio", models_loader="lmstudio_models",
               setup_hint="Route native /api/v1/chat or /api/v0 requests through the capture URL; final Write timing only."),
    EngineSpec("native", "Custom native timing", setup_hint="Route requests through the capture URL; an engine timing hook is required."),
)
_BY_KEY = {engine.key: engine for engine in _ENGINES}
if len(_BY_KEY) != len(_ENGINES) or "auto" in _BY_KEY:
    raise RuntimeError("Engine identifiers must be unique; auto is reserved for detection.")

# Precedence preserves the established response-format selection.
_RESPONSE_PARSERS = ("lmstudio_timing", "ollama_timing", "llamacpp_timing", "native_timing")

def engines():
    return _ENGINES

def backend_choices():
    return ("auto",) + tuple(engine.key for engine in _ENGINES)

def get_engine(key):
    try:
        return _BY_KEY[key]
    except (KeyError, TypeError):
        raise ValueError("Unknown engine adapter.") from None

def response_parsers():
    from . import adapters
    return tuple(getattr(adapters, name) for name in _RESPONSE_PARSERS)

def catalogue():
    return [{"id": engine.key, "name": engine.name, "collection": engine.collection,
             "setup": engine.setup_hint} for engine in _ENGINES]
