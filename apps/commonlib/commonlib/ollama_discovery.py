"""Discovery snapshot and URL persistence for the Ollama-backed modules.

Split out of `ollama_probe`: that module answers *where* a job runs, this one
reports the discovery state to the settings UI and writes a discovered URL back
to the env file when the configured one is stale.
"""
from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import setEnv
from commonlib.observability import get_logger
from commonlib.ollama_server_registry import OLLAMA_DISCOVERY_ENABLED, _host_ip, _is_lan_url, get_last_ollama_server
from commonlib.ollama_probe import PROBE_TIMEOUT, _candidate_urls, _is_auto_spec, _ping_url, resolve_ollama_url

logger = get_logger("commonlib.ollama_discovery")


def discovery_status(primary_url: str | None = None, *, log=None) -> dict:
    """Discovery snapshot for settings/UI: candidates, resolved server, and scope."""
    log = log or logger
    configured = primary_url or ""
    candidates = _candidate_urls(primary_url)
    resolved = resolve_ollama_url(primary_url=primary_url, timeout=PROBE_TIMEOUT, log=log)
    last = get_last_ollama_server() or {}
    return {
        "configured": configured,
        "auto": _is_auto_spec(primary_url),
        "candidates": list(candidates),
        "resolvedUrl": resolved,
        "serverIp": _host_ip(resolved) if resolved else last.get("ip"),
        "isLan": _is_lan_url(resolved) if resolved else bool(last.get("is_lan")),
        "reachable": resolved is not None,
        "discoveryEnabled": OLLAMA_DISCOVERY_ENABLED,
        "lastKnownUrl": last.get("url"),
    }


def maybe_persist_discovered_url(env_key: str, _primary_url: str | None, resolved_url: str | None, *, log=None) -> bool:
    """Persist discovered Ollama URL when config is unset or a stale discovered candidate."""
    if not env_key or not resolved_url:
        return False
    configured = (getEnvFile(env_key, "") or "").strip()
    if not configured or _is_auto_spec(configured):
        return False  # keep explicit auto/empty dynamic; do not overwrite user intent
    if configured == resolved_url:
        return False
    if configured not in _candidate_urls(None) and _ping_url(configured, PROBE_TIMEOUT, log or logger):
        return False  # explicit reachable custom value
    if not _ping_url(configured, PROBE_TIMEOUT, log or logger):
        setEnv(env_key, resolved_url)
        (log or logger).info("ollama.discovery_persisted", env_key=env_key, configured=configured, resolved=resolved_url, reason="stale")
        return True
    return False
