"""Discovery snapshot and URL persistence for the Ollama-backed modules.

Split out of `ollama_probe`: that module answers *where* a job runs, this one
reports the discovery state to the settings UI and writes a discovered URL back
to the env file when the configured one is stale.
"""
from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import setEnv
from commonlib.observability import get_logger
from commonlib.ollama.ollama_server_registry import (
    OLLAMA_DISCOVERY_ENABLED, OLLAMA_DISCOVERY_PORT, _host_ip, _is_lan_url, disabled_server_entries, get_last_ollama_server, is_server_disabled,
)
from commonlib.ollama.ollama_probe import PROBE_TIMEOUT, _candidate_urls, _is_auto_spec, _ping_url, resolve_ollama_url
from commonlib.network.discovery import get_local_ip
from commonlib.network.ollama_discovery import discover_ollama_hosts
from commonlib.network.ollama_verify import verify_ollama

logger = get_logger("commonlib.ollama.ollama_discovery")


def _url(host: str) -> str:
    return f"http://{host}:{OLLAMA_DISCOVERY_PORT}"


def list_available_ollama_urls(*, log=None) -> list[dict]:
    """Verified local/LAN Ollama servers for settings selection."""
    log = log or logger
    found: list[dict] = []
    seen: set[str] = set()

    def add(host: str, *, is_lan: bool) -> None:
        url = _url(host)
        ip = _host_ip(url)
        if ip in seen or not verify_ollama(host, OLLAMA_DISCOVERY_PORT, timeout=2):
            return
        seen.add(ip)
        found.append({"url": url, "ip": ip, "isLan": is_lan, "disabled": is_server_disabled(url)})

    local_ip = get_local_ip()
    local_hosts = [h for h in ("127.0.0.1", local_ip, "host.docker.internal") if h]
    for host in local_hosts:
        add(host, is_lan=False)
    if OLLAMA_DISCOVERY_ENABLED:
        for host in discover_ollama_hosts() or []:
            if host == local_ip:
                continue
            add(host, is_lan=True)
    log.info("ollama.available_servers", count=len(found))
    return found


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
        "disabledServers": list(disabled_server_entries()),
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
