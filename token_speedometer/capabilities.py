"""Describe observed timing fields without inventing engine capabilities."""
from .registry import get_engine

FEATURES = (("read", "Read / prefill"), ("write", "Write / decode"),
            ("live_write", "Live decode updates"))

def reported(source, read, write, live_write=False):
    return {"source": source, "read": bool(read), "write": bool(write),
            "live_write": bool(live_write)}

def build_report(config, value):
    backend = config.get("backend", "auto")
    try:
        engine = get_engine(backend)
    except ValueError:
        engine = None
    observed = value.get("capabilities") if value.get("online") else None
    result = {"backend": backend, "engine": engine.name if engine else "Automatic detection",
              "model": value.get("model") or config.get("model") or "Automatic selection",
              "connection": "connected" if value.get("online") else "unverified",
              "source": observed.get("source") if observed else None,
              "message": value.get("message", "")}
    for key, _label in FEATURES:
        available = observed.get(key) if observed else None
        result[key] = "reported" if available is True else "not_reported" if available is False else "unverified"
    return result

def format_report(report):
    labels = {"reported": "Timing fields reported", "not_reported": "Not reported by this connection",
              "unverified": "Not yet verified"}
    lines = ["Engine: " + report["engine"], "Model: " + report["model"],
             "Connection: " + ("Connected" if report["connection"] == "connected" else "Not yet verified"),
             "Source: " + (report.get("source") or "Awaiting engine timing"), ""]
    lines += [label + ": " + labels[report[key]] for key, label in FEATURES]
    lines += ["", "Reported fields can be present before a timed request completes.",
              "This report does not generate a request or test every model."]
    if report.get("message"):
        lines += ["", report["message"]]
    return "\n".join(lines)
