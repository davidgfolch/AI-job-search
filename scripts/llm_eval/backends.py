"""Model targets for the harness.

The harness does not carry a client of its own: it reuses the exact seam the
worker calls, so a measurement here is a measurement of production. `_query_job`
is private by name but `aiEnrich.dataExtractor` imports it the same way, and it
is the only entry point that accepts a backend and a model without reading them
from the environment.

Targets come from the shared registry, never from a list kept here:
`commonlib.cloud.cloud_llm.PROVIDERS` for the cloud providers and the `ollama`
pseudo-provider for a local server.
"""
from commonlib.cloud.cloud_llm import PROVIDERS, is_cloud
from commonlib.ollama.ollama_probe import resolve_ollama_url

from aiEnrich.aiEnrich_config import get_llm_backend, get_model, get_ollama_base_url, get_provider_model
from aiEnrich.companyExtractor import build_company_prompt
from aiEnrich.extraction_contract import query_and_parse, query_company
from aiEnrich.ollama_backend import _query_company, _query_job

OLLAMA = "ollama"


def backends() -> tuple[str, ...]:
    return (OLLAMA, *PROVIDERS)


def resolve_target(backend: str | None = None, model: str | None = None) -> tuple[str, str]:
    """The configured worker target, or the one the caller named."""
    backend = backend or get_llm_backend()
    if backend not in backends():
        raise ValueError(f"unknown backend {backend!r}; choose one of {', '.join(backends())}")
    if model:
        return backend, model
    return backend, get_provider_model(backend) if is_cloud(backend) else get_model()


def resolve_ollama_server(configured: str | None = None) -> str | None:
    """The server a host-side run should use, or None when no candidate answers.

    The env files usually pin `host.docker.internal` (correct inside the workers'
    container, unreachable from the host), so the harness resolves the same
    candidate list the workers use - once per run, instead of paying for the
    failed probe on every case.
    """
    return resolve_ollama_url(primary_url=configured or get_ollama_base_url())


def extract(case, backend: str, model: str, ollama_url: str | None = None) -> dict:
    """Structured extraction through the production prompt and retry policy."""
    result, _ = query_and_parse(lambda prompt: _query_job(prompt, backend, model, ollama_url=ollama_url), case.prompt())
    return result or {}


def company(case, backend: str, model: str, ollama_url: str | None = None) -> str | None:
    """The company question, with the worker's own prompt and schema."""
    name, _ = query_company(lambda prompt: _query_company(prompt, backend, model, ollama_url=ollama_url), build_company_prompt(case.title, case.markdown))
    return name


def run_case(case, backend: str, model: str, with_company: bool = False, ollama_url: str | None = None) -> dict:
    """One case; a backend failure is recorded rather than aborting the run."""
    try:
        result = dict(extract(case, backend, model, ollama_url))
        if with_company:
            result["company"] = company(case, backend, model, ollama_url)
        return result
    except Exception as ex:
        return {"error": f"{type(ex).__name__}: {ex}"}
