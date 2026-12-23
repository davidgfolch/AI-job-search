import time

from commonlib.cloud.cloud_llm import get_base_url, is_cloud, list_models
from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import getEnv, getEnvAll, setEnv
from commonlib.llm_profile import text_model
from commonlib.observability import get_logger
from commonlib.ollama.ollama_config import OLLAMA_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_HOST_FROM_DOCKER_BASE_URL, get_configured_ollama_url
from commonlib.ollama.ollama_discovery import discovery_status as ollama_discovery_status, list_available_ollama_urls
from commonlib.ollama.ollama_server_registry import disabled_server_entries
from repositories.scrapper_state_repository import ScrapperStateRepository

logger = get_logger("backend.services.settings_service")

_repo = ScrapperStateRepository()
_models_cache: dict[str, tuple[float, dict]] = {}


def _empty_models(provider: str) -> dict:
    return {"provider": provider, "models": [], "source": "fallback", "cached": False, "fetched_at": None}


def get_provider_models(provider: str, refresh: bool = False) -> dict:
    if provider != "ollama" and not is_cloud(provider):
        return _empty_models(provider)
    base = (get_configured_ollama_url() or "ollama") if provider == "ollama" else get_base_url(provider)
    cache_key = f"{provider}:{base}"
    ttl = int(getEnv("BACKEND_LLM_MODELS_CACHE_TTL_SECONDS", "604800"))
    cached = _models_cache.get(cache_key)
    if cached and not refresh and time.time() - cached[0] < ttl:
        return {**cached[1], "cached": True}
    try:
        models = list_models(provider)
    except Exception as e:
        logger.warning("provider.models_fetch_failed", provider=provider, error=str(e))
        return _empty_models(provider)
    if not models:
        return _empty_models(provider)
    fetched_at = time.time()
    payload = {"provider": provider, "models": models, "source": "live", "cached": False, "fetched_at": fetched_at}
    _models_cache[cache_key] = (fetched_at, payload)
    return payload

def get_env_settings() -> dict[str, str]:
    return getEnvAll()

def update_env_setting(key: str, value: str) -> dict[str, str]:
    setEnv(key, value)
    logger.info("settings.updated", key=key, count=1)
    return getEnvAll()

def update_env_settings_bulk(updates: dict[str, str]) -> dict[str, str]:
    from commonlib.environmentUtil import setEnvBulk
    setEnvBulk(updates)
    logger.info("settings.updated", count=len(updates))
    return getEnvAll()

def get_scrapper_state() -> dict:
    try:
        return _repo.get_all()
    except Exception as e:
        logger.exception("scrapper_state.read_failed", error=str(e))
        return {}

def update_scrapper_state(state: dict) -> dict:
    try:
        return _repo.replace_all(state)
    except Exception as e:
        logger.exception("scrapper_state.write_failed", error=str(e))
        return state


def _auto_assign_servers(modules: list[dict], available: list[dict]) -> dict[str, str]:
    enabled = [s for s in available if not s.get("disabled")]
    urls = [s["url"] for s in enabled]
    if not urls:
        return {}
    lan = [s["url"] for s in enabled if s.get("isLan")]
    local = [s["url"] for s in enabled if not s.get("isLan")]
    picks = (lan + local) or urls
    assigned = {}
    used: set[str] = set()
    for item in modules:
        configured = (getEnvFile(item["envKey"], "") or "").strip()
        if configured and configured not in ("auto", ""):
            assigned[item["envKey"]] = configured
            used.add(configured)
    for item in modules:
        key = item["envKey"]
        if key in assigned:
            continue
        choice = next((u for u in picks if u not in used), None) or picks[0]
        assigned[key] = choice
        used.add(choice)
    return assigned


def get_ollama_discovery() -> dict:
    modules = [
        {"module": "aienrich", "envKey": "AI_ENRICH_OLLAMA_BASE_URL", "label": "aiEnrich", "modelEnvKey": "AI_ENRICH_OLLAMA_MODEL"},
        {"module": "aienrichskill", "envKey": "AI_ENRICHSKILL_OLLAMA_BASE_URL", "label": "aiEnrichSkill", "modelEnvKey": "AI_ENRICHSKILL_OLLAMA_MODEL"},
    ]
    available = list_available_ollama_urls(log=logger)
    assignments = _auto_assign_servers(modules, available)
    rows = []
    base_options = ["auto", "lan-auto", OLLAMA_HOST_FROM_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_DOCKER_BASE_URL]
    for item in modules:
        configured = (getEnvFile(item["envKey"], "") or "").strip()
        suggested = assignments.get(item["envKey"])
        status = ollama_discovery_status((suggested if configured in ("", "auto") else configured) or None, log=logger)
        resolved = status.get("resolvedUrl")
        options = list(base_options)
        for server in available:
            url = server["url"]
            if url not in options:
                options.append(url)
        if resolved and resolved not in options:
            options.append(resolved)
        if configured and configured not in options and configured not in ("auto", "lan-auto", ""):
            options.append(configured)
        resolvedModel = (getEnvFile(item["modelEnvKey"], "") or "").strip() or text_model()
        rows.append({**item, **status, "configured": configured, "suggested": suggested, "options": options, "available": available, "resolvedModel": resolvedModel})
    return {"modules": rows, "available": available, "disabledServers": list(disabled_server_entries())}


def get_mysql_discovery() -> dict:
    from commonlib.sql.connection_manager import mysql_discovery_status
    return mysql_discovery_status()
