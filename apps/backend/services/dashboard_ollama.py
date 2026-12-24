import urllib.request

from commonlib.envFileUtil import getEnvFile
from commonlib.observability import get_logger
from commonlib.ollama.ollama_config import OLLAMA_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_HOST_FROM_DOCKER_BASE_URL
from commonlib.ollama.ollama_server_registry import _discover_ollama_lan_urls, _host_ip, _is_lan_url, get_last_ollama_server, is_server_disabled
from repositories.dashboard_ollama_repository import DashboardOllamaRepository

logger = get_logger("backend.services.dashboard_ollama")

OLLAMA_MODULES = (
    {"name": "aienrich", "label": "aiEnrich", "envKey": "AI_ENRICH_OLLAMA_BASE_URL", "backendEnv": "AI_ENRICH_LLM_BACKEND"},
    {"name": "aienrichskill", "label": "aiEnrichSkill", "envKey": "AI_ENRICHSKILL_OLLAMA_BASE_URL", "backendEnv": "AI_ENRICHSKILL_BACKEND"},
)
LOCAL_CANDIDATES = (OLLAMA_HOST_FROM_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_DOCKER_BASE_URL)
AUTO_SPECS = {"", "auto", "lan-auto"}


def _env_int(key: str, default: int) -> int:
    raw = (getEnvFile(key, "") or "").strip()
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _normalize(url: str | None) -> str | None:
    value = (url or "").strip().rstrip("/")
    if not value or value.lower() in AUTO_SPECS:
        return None
    return value


def _raw_configured(module: dict) -> str | None:
    value = (getEnvFile(module["envKey"], "") or "").strip()
    return value or None


def _backend(module: dict) -> str:
    return (getEnvFile(module["backendEnv"], "ollama") or "ollama").strip().lower()


def _probe_url(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/version", timeout=_env_int("BACKEND_DASHBOARD_OLLAMA_PROBE_TIMEOUT_SECONDS", 3)) as resp:
            return resp.status == 200
    except Exception as e:
        logger.debug("ollama.dashboard_probe_failed", error=str(e), base_url=url)
        return False


def _collect_urls(configured: dict, usages: dict) -> tuple[list[str], set[str]]:
    urls: list[str] = []
    explicit: set[str] = set()

    def add(url: str | None, *, known: bool = True) -> None:
        value = _normalize(url)
        if not value:
            return
        if value not in urls:
            urls.append(value)
        if known:
            explicit.add(value)

    last = get_last_ollama_server() or {}
    add(last.get("url"))
    for module in OLLAMA_MODULES:
        add(configured.get(module["name"]))
    for usage in usages.values():
        for server in usage["servers"]:
            add(server["url"])
        for url in usage["active"]:
            add(url)
    try:
        for url in _discover_ollama_lan_urls(logger):
            add(url)
    except Exception as e:
        logger.debug("ollama.discovery_failed", error=str(e))
    for url in LOCAL_CANDIDATES:
        add(url, known=False)
    return urls, explicit


def _server_entry(url: str, reachable: bool, usages: dict) -> dict:
    active_modules = [m["name"] for m in OLLAMA_MODULES if url in usages[m["name"]]["active"]]
    used_by = [m["name"] for m in OLLAMA_MODULES if any(s["url"] == url for s in usages[m["name"]]["servers"])]
    last_used = [s["lastUsedAt"] for m in OLLAMA_MODULES for s in usages[m["name"]]["servers"] if s["url"] == url and s["lastUsedAt"]]
    return {
        "url": url,
        "ip": _host_ip(url),
        "isLan": _is_lan_url(url),
        "reachable": reachable,
        "disabled": is_server_disabled(url),
        "busy": bool(active_modules),
        "activeModules": active_modules,
        "usedBy": used_by,
        "lastUsedAt": max(last_used) if last_used else None,
    }


def _module_entry(module: dict, configured: dict, usages: dict) -> dict:
    usage = usages[module["name"]]
    backend = _backend(module)
    return {
        "name": module["name"],
        "label": module["label"],
        "backend": backend,
        "usesOllama": backend == "ollama",
        "configuredUrl": configured.get(module["name"]),
        "activeServers": usage["active"],
        "lastServer": usage["lastServer"],
        "lastUsedAt": usage["lastUsedAt"],
        "servers": usage["servers"],
    }


def get_ollama_observability(repository=None) -> dict:
    """Build the Ollama servers and per-module usage block for the dashboard."""
    repo = repository or DashboardOllamaRepository()
    window = _env_int("BACKEND_DASHBOARD_OLLAMA_USAGE_WINDOW_SECONDS", 1800)
    configured = {m["name"]: _normalize(_raw_configured(m)) for m in OLLAMA_MODULES}
    usages = {m["name"]: repo.read_usage(m["name"], window_seconds=window) for m in OLLAMA_MODULES}
    urls, explicit = _collect_urls(configured, usages)
    servers = []
    for url in urls:
        reachable = _probe_url(url)
        if not reachable and url not in explicit:
            continue
        servers.append(_server_entry(url, reachable, usages))
    servers.sort(key=lambda s: (not s["reachable"], not s["busy"], s["isLan"], s["url"]))
    modules = [_module_entry(m, configured, usages) for m in OLLAMA_MODULES]
    return {"servers": servers, "modules": modules}
