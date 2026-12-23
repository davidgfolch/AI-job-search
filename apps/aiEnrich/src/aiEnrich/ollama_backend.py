from commonlib.cloud.cloud_llm import chat as query_cloud, is_cloud, ping as ping_cloud
from commonlib.ollama.ollama_client import query_ollama
from commonlib.ollama.ollama_discovery import maybe_persist_discovered_url
from commonlib.ollama.ollama_probe import forget_server
from commonlib.ollama.ollama_probe import resolve_ollama_url as probe_resolve_ollama_url
from commonlib.observability import get_logger
from .aiEnrich_config import (
    get_backend, get_ollama_base_url, get_timeout_job,
    get_max_ollama_failures, get_openrouter_base_url, get_openrouter_fallback_model,
)
from .extraction_contract import COMPANY_SCHEMA, EXTRACTION_SCHEMA
from .openrouter_client import SYSTEM_PROMPT, ping_openrouter, query_openrouter

logger = get_logger("aiEnrich.ollama_backend")

_resolved_ollama_url: str | None = None
ollama_consecutive_failures = 0


def _get_ollama_base_url() -> str:
    return _resolved_ollama_url or get_ollama_base_url()


def _query_job(prompt: str, backend: str, model: str, response_schema: dict | None = None, *, ollama_url: str | None = None):
    if backend == "openrouter":
        return query_openrouter(
            prompt=prompt, model=model, base_url=get_openrouter_base_url(), timeout=get_timeout_job(), json_mode=False,
            fallback_model=get_openrouter_fallback_model(),
        )
    if is_cloud(backend):
        return query_cloud(
            backend,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            timeout=get_timeout_job(), json_mode=False, model=model,
        )
    return query_ollama(
        prompt=prompt, model=model, primary_url=ollama_url or _get_ollama_base_url(), timeout=get_timeout_job(), json_mode=True,
        response_schema=response_schema or EXTRACTION_SCHEMA, return_metadata=True, owner="aiEnrich", log=logger,
    )


def _query_company(prompt: str, backend: str, model: str, *, ollama_url: str | None = None):
    """Company-only request, constrained with COMPANY_SCHEMA.

    EXTRACTION_SCHEMA must never be reused here: Ollama grammar-constrains the reply to it and its
    additionalProperties=false forbids `company`, so every response failed with "missing fields: company".
    """
    return _query_job(prompt, backend, model, COMPANY_SCHEMA, ollama_url=ollama_url)


def ping_backend() -> bool:
    global _resolved_ollama_url
    backend = get_backend()
    if backend == "openrouter":
        return ping_openrouter(base_url=get_openrouter_base_url())
    if is_cloud(backend):
        return ping_cloud(backend)
    # Liveness checks reuse the cached server while it answers. When it stops
    # answering, drop it and resolve again: the LAN host may have gone to sleep
    # and come back on another DHCP address, so pinging the cached URL forever
    # would never find it again.
    configured = get_ollama_base_url()
    url = probe_resolve_ollama_url(primary_url=configured, log=logger, timeout=5)
    if url is None and _resolved_ollama_url is not None:
        logger.warning("ollama.resolved_unreachable", base_url=_resolved_ollama_url)
        forget_server(_resolved_ollama_url)
    if url is not None:
        maybe_persist_discovered_url("AI_ENRICH_OLLAMA_BASE_URL", configured, url, log=logger)
    _resolved_ollama_url = url
    return _resolved_ollama_url is not None


def _check_backend_available() -> bool:
    global ollama_consecutive_failures
    if ping_backend():
        ollama_consecutive_failures = 0
        return True
    ollama_consecutive_failures += 1
    backend = get_backend()
    max_failures = get_max_ollama_failures()
    logger.error("ai.unreachable", backend=backend, consecutive_failures=ollama_consecutive_failures, max_failures=max_failures)
    if ollama_consecutive_failures == max_failures:
        # Keep waiting: exiting here turned a sleeping Ollama server into a restart
        # storm that starved the database on resume. Discovery needs another chance.
        logger.critical("ollama.waiting_after_failures", consecutive_failures=ollama_consecutive_failures)
    return False
