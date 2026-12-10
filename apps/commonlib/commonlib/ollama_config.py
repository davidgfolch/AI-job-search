"""Centralized Ollama server URL configuration and fallback ordering.

Single source of truth for the Ollama server URLs used across all modules.
Runtime override is done via the dedicated env var per module (e.g.
`AI_ENRICH_OLLAMA_BASE_URL`), whose default falls back to the constants below.
`ollama_candidate_urls` provides the ordered fallback chain used when the
primary URL is unreachable (containerized service -> host via Docker -> host).
"""
from commonlib.environmentUtil import getEnv

OLLAMA_HOST_BASE_URL = "http://localhost:11434"
OLLAMA_DOCKER_BASE_URL = "http://ollama:11434"
OLLAMA_HOST_FROM_DOCKER_BASE_URL = "http://host.docker.internal:11434"

# Backend (FastAPI) API URL fallbacks, mirroring the Ollama chain so enrichment
# workers reach the backend whether running on the host or inside Docker.
BACKEND_HOST_BASE_URL = "http://localhost:8000"
BACKEND_DOCKER_BASE_URL = "http://backend:8000"
BACKEND_HOST_FROM_DOCKER_BASE_URL = "http://host.docker.internal:8000"

_MODULE_OLLAMA_URL_ENVS = (
    "AI_ENRICH_OLLAMA_BASE_URL",
    "AI_ENRICHSKILL_OLLAMA_BASE_URL",
    "OLLAMA_BASE_URL",
)

MAX_NEW_TOKENS_ENVS = ("AI_ENRICH_MAX_NEW_TOKENS", "AI_ENRICHSKILL_MAX_NEW_TOKENS")
NUM_CTX_ENVS = ("AI_ENRICH_NUM_CTX", "AI_ENRICHSKILL_NUM_CTX")
REPEAT_PENALTY_ENVS = ("COMMONLIB_REPEAT_PENALTY", "AI_ENRICHSKILL_REPEAT_PENALTY")
THINK_ENVS = ("COMMONLIB_OLLAMA_THINK",)
# Ollama's repeat_penalty also penalizes tokens already present in the prompt, so any value above 1.0
# suppresses repeating the very technologies named in the job offer: at 1.3 the extraction collapsed to
# the shortest schema-valid output (empty technology lists, null salary) instead of degenerating into
# loops. Degenerate loops are already bounded by num_predict and detected through done_reason="length".
DEFAULT_REPEAT_PENALTY = 1.0
# Thinking models spend `num_predict` tokens reasoning before the JSON starts, so the extraction truncates
# (done_reason="length") on slower/smaller machines. Structured extraction gains nothing from that trace,
# so thinking is off unless explicitly enabled.
DEFAULT_THINK = False
MAX_NUM_CTX = 32768


def ollama_candidate_urls(primary: str | None = None) -> tuple[str, ...]:
    """Ordered, deduplicated URLs to try, primary first and then the shared fallback chain."""
    urls = [primary] if primary else []
    for url in (OLLAMA_HOST_FROM_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_DOCKER_BASE_URL):
        if url not in urls:
            urls.append(url)
    return tuple(urls)


def backend_candidate_urls(primary: str | None = None) -> tuple[str, ...]:
    """Ordered, deduplicated backend API URLs to try, primary first and then fallbacks."""
    urls = [primary] if primary else []
    for url in (
        BACKEND_DOCKER_BASE_URL,
        BACKEND_HOST_FROM_DOCKER_BASE_URL,
        BACKEND_HOST_BASE_URL,
    ):
        if url not in urls:
            urls.append(url)
    return tuple(urls)


def ollama_probe_urls() -> tuple[str, ...]:
    """Every plausible Ollama server for liveness checks, deduplicated.

    Expands each configured module URL (via `getEnv`) through
    `ollama_candidate_urls`, then appends the shared fallback set for
    environments where no module URL is set (e.g. the backend container).
    """
    urls = []
    for env_var in _MODULE_OLLAMA_URL_ENVS:
        primary = getEnv(env_var)
        if primary:
            for url in ollama_candidate_urls(primary):
                if url not in urls:
                    urls.append(url)
    for url in (OLLAMA_HOST_FROM_DOCKER_BASE_URL, OLLAMA_HOST_BASE_URL, OLLAMA_DOCKER_BASE_URL):
        if url not in urls:
            urls.append(url)
    return tuple(urls)


def get_configured_ollama_url() -> str | None:
    """The first Ollama URL any module configured, or None when none is set.

    Shared by everything that has to reach the same server the AI modules use:
    `resolve_ollama_url()` takes it as the primary candidate, and
    `scripts/install.sh` asks for it before pulling models so the download lands
    on the host that will actually serve them.
    """
    return next((url for env in _MODULE_OLLAMA_URL_ENVS if (url := getEnv(env))), None)


def get_num_predict() -> int:
    for env in MAX_NEW_TOKENS_ENVS:
        value = getEnv(env)
        if value:
            return int(value)
    return 2048


def get_num_ctx(prompt: str, num_predict: int) -> int:
    for env in NUM_CTX_ENVS:
        value = getEnv(env)
        if value:
            return min(int(value), MAX_NUM_CTX)
    required = len(prompt) // 3 + num_predict
    bucketed = max(2048, ((required + 2047) // 2048) * 2048)
    return min(bucketed, MAX_NUM_CTX)


def get_think() -> bool:
    for env in THINK_ENVS:
        value = getEnv(env)
        if value:
            return value.strip().lower() in ("1", "true", "yes", "on")
    return DEFAULT_THINK


def get_repeat_penalty() -> float:
    for env in REPEAT_PENALTY_ENVS:
        value = getEnv(env)
        if value:
            return float(value)
    return DEFAULT_REPEAT_PENALTY


def strip_provider_prefix(model: str) -> str:
    if "/" in model:
        return model.split("/", 1)[1]
    return model