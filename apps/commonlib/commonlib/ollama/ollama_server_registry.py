"""Where the Ollama-backed modules find their server.

Split out of `ollama_probe` (which re-exports the entry points): this module owns the
process-wide *learned* server and the LAN discovery scan, while `ollama_probe` owns the
liveness/inference probes and the try order over the configured candidates.
"""
import os
import socket
from urllib.parse import urlsplit

from commonlib.envFileUtil import getEnvList
from commonlib.observability import get_logger

logger = get_logger("commonlib.ollama.ollama_server_registry")

OLLAMA_DISCOVERY_ENABLED = os.getenv("COMMONLIB_OLLAMA_DISCOVERY", "True").strip().lower() not in ("false", "0", "no")
OLLAMA_DISCOVERY_PORT = 11434
AUTO_URL_SPECS = ("auto", "discover", "lan-auto")
LAN_AUTO_SPECS = ("lan-auto",)
DISABLED_SERVERS_ENV = "COMMONLIB_OLLAMA_DISABLED_SERVERS"

_LAST_OLLAMA_SERVER: dict = {"url": None, "ip": None, "is_lan": False}
_DEFAULT_LOCAL_HOSTS = ("localhost", "127.0.0.1", "host.docker.internal", "ollama")


def local_hosts() -> tuple[str, ...]:
    """Hosts that never count as LAN; read per call so Settings edits apply without a restart."""
    return getEnvList("COMMONLIB_OLLAMA_LOCAL_HOSTS") or _DEFAULT_LOCAL_HOSTS


def get_last_ollama_server() -> dict:
    """Last-known reachable Ollama server, shared by all modules in this process.

    Modules that need to reach Ollama (backend dashboard, aiEnrich, aiEnrichSkill,
    …) read this instead of rediscovering from scratch, so they all agree on the
    same server until it stops answering."""
    return dict(_LAST_OLLAMA_SERVER)


def _host_ip(url: str) -> str:
    """Identity of a server for deduplication: its IP, so one host reached under two names counts once."""
    host = urlsplit(url).hostname or url
    try:
        return socket.gethostbyname(host)
    except Exception:
        return host


def disabled_server_entries() -> tuple[str, ...]:
    """Servers turned off in /settings (`COMMONLIB_OLLAMA_DISABLED_SERVERS`, CSV of URLs or hosts)."""
    return getEnvList(DISABLED_SERVERS_ENV)


def _normalise_server_url(value: str) -> str:
    value = (value or "").strip().lower().rstrip("/")
    if value and "://" not in value:
        return f"http://{value}"
    return value


def is_server_disabled(url: str) -> bool:
    """True when `url` (or its host/IP) is listed in `COMMONLIB_OLLAMA_DISABLED_SERVERS`."""
    entries = disabled_server_entries()
    if not entries or not url:
        return False
    parts = urlsplit(url if "://" in url else f"http://{url}")
    host = (parts.hostname or "").lower()
    netloc = (parts.netloc or "").lower()
    normalised = _normalise_server_url(url)
    keys = {host, netloc, normalised, _host_ip(url).lower()}
    for entry in entries:
        raw = entry.strip().lower().rstrip("/")
        if not raw:
            continue
        entry_host = (urlsplit(raw).hostname or raw) if "://" in raw else raw.split(":", 1)[0]
        if raw in keys or entry_host in keys or _normalise_server_url(raw) == normalised:
            return True
    return False


def _is_lan_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    if host in local_hosts():
        return False
    ip = _host_ip(url)
    return bool(ip) and not ip.startswith("127.")


def _record_ollama_server(url: str, log) -> None:
    """Remember `url` as the last-known Ollama server (IP + LAN scope)."""
    ip = _host_ip(url)
    is_lan = _is_lan_url(url)
    _LAST_OLLAMA_SERVER.update({"url": url, "ip": ip, "is_lan": is_lan})
    log.info("ollama.server_learned", base_url=url, ip=ip, lan=is_lan)


def _discover_ollama_lan_url(log=None, *, exclude_local: bool = False) -> str | None:
    """Scan the LAN for an Ollama server, or None when disabled / nothing is found."""
    if not OLLAMA_DISCOVERY_ENABLED:
        return None
    log = log or logger
    try:
        from commonlib.network.ollama_resolve import auto_discover_host
        host = auto_discover_host(exclude_local=exclude_local)
    except Exception as e:
        log.warning("ollama.discovery_failed", error=str(e))
        return None
    if not host:
        return None
    url = f"http://{host}:{OLLAMA_DISCOVERY_PORT}"
    if is_server_disabled(url):
        return None
    log.info("ollama.lan_discovered", base_url=url, exclude_local=exclude_local)
    return url


def _discover_ollama_lan_urls(log=None, *, exclude_local: bool = False) -> list[str]:
    """Every enabled LAN Ollama server URL, first the cached/last-discovered one."""
    if not OLLAMA_DISCOVERY_ENABLED:
        return []
    log = log or logger
    urls: list[str] = []
    first = _discover_ollama_lan_url(log, exclude_local=exclude_local)
    if first:
        urls.append(first)
    try:
        from commonlib.network.ollama_resolve import auto_discover_hosts
        hosts = auto_discover_hosts(exclude_local=exclude_local)
    except Exception as e:
        log.warning("ollama.discovery_failed", error=str(e))
        hosts = []
    for host in hosts or []:
        url = f"http://{host}:{OLLAMA_DISCOVERY_PORT}"
        if url not in urls and not is_server_disabled(url):
            urls.append(url)
    return urls
