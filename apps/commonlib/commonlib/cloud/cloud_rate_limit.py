"""Per-provider request pacing for the free-tier cloud LLM providers.

The ceilings are published by each provider (see READMEs/LLM_PROVIDERS.md).
Keeping them in constants lets every worker share one limiter instead of
bursting a batch into HTTP 429 responses.
"""
import threading
import time

from commonlib.observability import get_logger

logger = get_logger("commonlib.cloud.cloud_rate_limit")

OPENROUTER = "openrouter"
GEMINI = "gemini"
GROQ = "groq"
CEREBRAS = "cerebras"
HF_INFERENCE = "hf-inference"

MAX_REQUESTS_PER_MINUTE = {
    OPENROUTER: 20,
    GEMINI: 10,
    # Groq's free plan is 8K tokens/min and a skill prompt uses ~2K tokens.
    GROQ: 3,
    CEREBRAS: 5,
    HF_INFERENCE: 10,
}
MAX_REQUESTS_PER_DAY = {
    OPENROUTER: 50,
    GEMINI: 20,
    GROQ: 100,
    CEREBRAS: 100,
    HF_INFERENCE: 100,
}
REQUEST_WINDOW_SECONDS = 60
RATE_LIMIT_COOLDOWN_SECONDS = 60

_rate_lock = threading.Lock()
_request_times: dict[str, list[float]] = {}
_daily_requests: dict[str, tuple[str, int]] = {}
_blocked_until: dict[str, float] = {}


def get_max_requests(provider: str) -> tuple[int | None, int | None]:
    return MAX_REQUESTS_PER_MINUTE.get(provider), MAX_REQUESTS_PER_DAY.get(provider)


def is_provider_blocked(provider: str) -> bool:
    """True while a 429 cooldown is active or the daily request cap is reached."""
    _, rpd = get_max_requests(provider)
    with _rate_lock:
        now = time.time()
        if _blocked_until.get(provider, 0.0) > now:
            return True
        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        stored_day, count = _daily_requests.get(provider, (day, 0))
        return stored_day == day and rpd is not None and count >= rpd


def acquire_request_slot(provider: str) -> bool:
    """Wait for the provider's per-minute budget or refuse when the daily cap or cooldown is hit."""
    rpm, rpd = get_max_requests(provider)
    with _rate_lock:
        now = time.time()
        if _blocked_until.get(provider, 0.0) > now:
            logger.warning("cloud.rate_limit_cooldown", provider=provider, wait_seconds=round(_blocked_until[provider] - now, 1))
            return False
        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        stored_day, count = _daily_requests.get(provider, (day, 0))
        if stored_day != day:
            count = 0
        if rpd is not None and count >= rpd:
            logger.warning("cloud.daily_limit_reached", provider=provider, limit=rpd)
            return False
        timestamps = [t for t in _request_times.get(provider, []) if now - t < REQUEST_WINDOW_SECONDS]
        if rpm is not None and len(timestamps) >= rpm:
            wait = REQUEST_WINDOW_SECONDS - (now - timestamps[0])
            if wait > 0:
                logger.info("cloud.rate_limit_wait", provider=provider, wait_seconds=round(wait, 2))
                time.sleep(wait)
                now = time.time()
                timestamps = [t for t in timestamps if now - t < REQUEST_WINDOW_SECONDS]
                while len(timestamps) >= rpm:
                    timestamps.pop(0)
        timestamps.append(now)
        _request_times[provider] = timestamps
        _daily_requests[provider] = (day, count + 1)
        return True


def retry_after_seconds(response) -> float | None:
    headers = getattr(response, "headers", None)
    value = headers.get("Retry-After") if hasattr(headers, "get") else None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return None


def is_rate_limited(exc: Exception) -> bool:
    response = getattr(exc, "response", None)
    return getattr(response, "status_code", None) == 429


def block_provider(provider: str, retry_after: float | None) -> None:
    delay = retry_after if retry_after is not None else RATE_LIMIT_COOLDOWN_SECONDS
    with _rate_lock:
        _blocked_until[provider] = max(_blocked_until.get(provider, 0.0), time.time() + delay)
