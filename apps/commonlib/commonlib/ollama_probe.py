"""Server selection for the Ollama-backed AI enrichment modules.

Split out of `ollama_client` (which builds and dispatches the actual job): this
module answers *where* a job should run — the configured fallback candidates,
the LAN discovery scan, the `/api/tags` liveness ping and the one-token
inference probe.

Every candidate is probed before the real job is sent: a liveness probe
(`GET /api/tags`) picks the reachable server, then a one-token generation
(`POST /api/generate`) confirms it can actually run inference, so a server that
answers the API but has a wedged runner is skipped instead of blocking the whole
generation timeout. When no configured candidate answers, the LAN is scanned for
an Ollama server on port 11434 unless `COMMONLIB_OLLAMA_DISCOVERY` is disabled;
passing `auto` (or `discover`) as the primary URL goes straight to it.
"""
import os
import time
from collections.abc import Iterator

import requests

from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import setEnv
from commonlib.observability import get_logger
from commonlib.ollama_config import ollama_candidate_urls
from commonlib.ollama_server_registry import (  # noqa: F401 - re-exported: existing importers treat this module as the entry point
    AUTO_URL_SPECS, OLLAMA_DISCOVERY_ENABLED, OLLAMA_DISCOVERY_PORT, _discover_ollama_lan_url, _host_ip,
    _is_lan_url, _record_ollama_server, get_last_ollama_server,
)

logger = get_logger("commonlib.ollama_probe")

PROBE_TIMEOUT = 5
INFERENCE_PROBE_TIMEOUT = int(os.getenv("COMMONLIB_OLLAMA_PROBE_TIMEOUT", "30"))
PROBE_CACHE_SECONDS = int(os.getenv("COMMONLIB_OLLAMA_PROBE_CACHE_SECONDS", "300"))

_logged_fallback_urls: set[str] = set()
_probed_servers: dict[str, float] = {}


def _candidate_urls(primary_url: str | None) -> tuple[str, ...]:
    return ollama_candidate_urls(primary_url)


def _is_auto_spec(primary_url: str | None) -> bool:
    """True when the configured primary URL asks for LAN discovery instead of a host."""
    return isinstance(primary_url, str) and primary_url.strip().lower() in AUTO_URL_SPECS


def _ping_url(url: str, timeout: int, log) -> bool:
    try:
        resp = requests.get(f"{url.rstrip('/')}/api/tags", timeout=timeout)
        resp.raise_for_status()
        return True
    except Exception as e:
        log.debug("ollama.probe_failed", error=str(e), base_url=url)
        return False


def resolve_ollama_url(primary_url: str | None = None, timeout: int = PROBE_TIMEOUT, *, log=None) -> str | None:
    """Return the URL of the first reachable Ollama server, or None if none respond.

    The last-known server (from a previous successful discovery) is probed first
    with a fresh request — no cache — so a server that came back up is detected
    immediately instead of waiting out a TTL. If it no longer answers, the
    configured candidates and the LAN scan are tried as fallbacks."""
    log = log or logger
    # 1. Last-known server first: fresh probe, no cache.
    last = get_last_ollama_server()
    last_url = last.get("url") if last else None
    if last_url and _ping_url(last_url, timeout, log):
        return last_url
    # 2. auto spec -> straight to LAN discovery.
    if _is_auto_spec(primary_url):
        url = _discover_ollama_lan_url(log)
        if url is None:
            log.error("ollama.unreachable", candidates=(primary_url,))
        else:
            _record_ollama_server(url, log)
        return url
    # 3. Configured candidates, then LAN scan as a last resort.
    candidates = _candidate_urls(primary_url)
    tried = {_host_ip(url) for url in candidates}
    resolved = next((url for url in candidates if _ping_url(url, timeout, log)), None)
    if resolved is None:
        discovered = _discover_ollama_lan_url(log)
        resolved = discovered if discovered is not None and _host_ip(discovered) not in tried else None
    if resolved is not None:
        _record_ollama_server(resolved, log)
        if resolved != candidates[0] and resolved not in _logged_fallback_urls:
            _logged_fallback_urls.add(resolved)
            log.info("ollama.fallback_active", base_url=resolved)
    else:
        log.error("ollama.unreachable", candidates=candidates)
    return resolved


def ping_ollama(primary_url: str | None = None, timeout: int = PROBE_TIMEOUT, *, log=None) -> bool:
    return resolve_ollama_url(primary_url=primary_url, timeout=timeout, log=log) is not None


def _probe_inference(url: str, model: str, options: dict | None, log) -> bool:
    """Ask for a single token before the real job: a server whose runner is stuck
    answers `/api/tags` but never returns from `/api/generate`, so only this probe
    can rule it out without paying the whole generation timeout.

    The job's own options are reused and only `num_predict` shrinks: a different
    `num_ctx` makes Ollama reload the model, once for the probe and again for the job."""
    payload = {"model": model, "prompt": "ping", "stream": False, "options": {**(options or {}), "num_predict": 1}}
    try:
        resp = requests.post(f"{url.rstrip('/')}/api/generate", json=payload, timeout=INFERENCE_PROBE_TIMEOUT)
        resp.raise_for_status()
    except Exception as e:
        log.warning("ollama.inference_probe_failed", error=str(e), base_url=url, timeout=INFERENCE_PROBE_TIMEOUT)
        return False
    log.info("ollama.inference_probe_ok", base_url=url, model=model)
    return True


def _server_ready(url: str, payload: dict, log) -> bool:
    """Probe a server at most once per `PROBE_CACHE_SECONDS`: the first success is
    remembered and every following job goes straight to inference instead of
    re-connecting. A timeout or a failed probe drops it, so a wedged runner is
    detected again by the next job rather than trusted forever."""
    now = time.monotonic()
    last_ok = _probed_servers.get(url)
    if last_ok is not None and now - last_ok < PROBE_CACHE_SECONDS:
        return True
    if not _probe_inference(url, payload.get("model", ""), payload.get("options"), log):
        _probed_servers.pop(url, None)
        return False
    _probed_servers[url] = now
    return True


def forget_server(url: str) -> None:
    """Drop the probe cache entry of `url`: a job that timed out means the server
    went away mid-flight, so the next job must probe it again instead of trusting it."""
    _probed_servers.pop(url, None)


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


def healthy_urls(primary_url: str | None, payload: dict, log) -> Iterator[str]:
    """Yield, in try order, the servers that should receive `payload`.

    Candidates are probed lazily: the caller only asks for the next URL after its
    query to the previous one got nothing, so the servers down the list are not
    even probed while the current one still answers. When every configured
    candidate is exhausted, the LAN discovery result is offered as a last resort,
    unless it only leads back to an already-tried host (`host.docker.internal`
    and its gateway IP are the same server under two names)."""
    if _is_auto_spec(primary_url):
        last_url = (get_last_ollama_server() or {}).get("url")
        discovered = last_url if last_url and _server_ready(last_url, payload, log) else _discover_ollama_lan_url(log)
        if discovered is not None and _server_ready(discovered, payload, log):
            yield discovered
        return
    candidates = _candidate_urls(primary_url)
    tried = {_host_ip(url) for url in candidates}
    # The server learned by a previous job (possibly a LAN one) is probed first,
    # so a cache hit never falls through to the discovery scan.
    last_url = (get_last_ollama_server() or {}).get("url")
    if last_url and _host_ip(last_url) not in tried and _server_ready(last_url, payload, log):
        yield last_url
    for url in candidates:
        if _server_ready(url, payload, log):
            yield url
    discovered = _discover_ollama_lan_url(log)
    if discovered is not None and _host_ip(discovered) not in tried and _server_ready(discovered, payload, log):
        yield discovered
