"""Ollama parallelism configuration shared by the Ollama-backed workers.

`COMMONLIB_OLLAMA_MAX_PARALLEL` caps how many requests a worker may keep in
flight at once. `auto` (the default) allows one request per idle enabled
server, capped at `DEFAULT_MAX_PARALLEL`.
"""
from commonlib.envFileUtil import getEnvFile

DEFAULT_MAX_PARALLEL = 2
MAX_PARALLEL_ENV = "COMMONLIB_OLLAMA_MAX_PARALLEL"


def get_ollama_max_parallel() -> int:
    raw = (getEnvFile(MAX_PARALLEL_ENV, "auto") or "auto").strip().lower()
    if raw in ("", "auto"):
        return DEFAULT_MAX_PARALLEL
    try:
        return max(1, int(raw))
    except ValueError:
        return DEFAULT_MAX_PARALLEL
