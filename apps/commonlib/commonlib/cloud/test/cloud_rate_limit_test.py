from unittest.mock import MagicMock, patch

import pytest

from commonlib.cloud import cloud_rate_limit as limits
from commonlib.cloud.cloud_rate_limit import (
    CEREBRAS, GEMINI, GROQ, HF_INFERENCE, OPENROUTER, RATE_LIMIT_COOLDOWN_SECONDS,
    acquire_request_slot, block_provider, get_max_requests, is_rate_limited, retry_after_seconds,
)


@pytest.fixture(autouse=True)
def _reset_rate_limit_state():
    limits._request_times.clear()
    limits._daily_requests.clear()
    limits._blocked_until.clear()
    yield
    limits._request_times.clear()
    limits._daily_requests.clear()
    limits._blocked_until.clear()


@pytest.mark.parametrize("provider", [OPENROUTER, GEMINI, GROQ, CEREBRAS, HF_INFERENCE])
def test_every_provider_has_positive_request_limits(provider):
    rpm, rpd = get_max_requests(provider)
    assert rpm > 0
    assert rpd > 0


def test_acquire_waits_for_the_per_minute_window():
    limits._request_times[GROQ] = [0.0] * limits.MAX_REQUESTS_PER_MINUTE[GROQ]
    with patch("commonlib.cloud.cloud_rate_limit.time.time", return_value=30.0), \
         patch("commonlib.cloud.cloud_rate_limit.time.sleep") as sleep:
        assert acquire_request_slot(GROQ) is True
    sleep.assert_called_once_with(30.0)
    assert len(limits._request_times[GROQ]) == limits.MAX_REQUESTS_PER_MINUTE[GROQ]


def test_acquire_refuses_when_daily_cap_is_reached():
    day = limits.time.strftime("%Y-%m-%d", limits.time.gmtime(limits.time.time()))
    limits._daily_requests[OPENROUTER] = (day, limits.MAX_REQUESTS_PER_DAY[OPENROUTER])
    assert acquire_request_slot(OPENROUTER) is False
    assert OPENROUTER not in limits._request_times


def test_daily_counter_resets_on_next_day():
    limits._daily_requests[OPENROUTER] = ("2000-01-01", limits.MAX_REQUESTS_PER_DAY[OPENROUTER])
    assert acquire_request_slot(OPENROUTER) is True
    assert limits._daily_requests[OPENROUTER][1] == 1


def test_acquire_refuses_during_rate_limit_cooldown():
    with patch("commonlib.cloud.cloud_rate_limit.time.time", return_value=100.0):
        limits._blocked_until[GEMINI] = 160.0
        assert acquire_request_slot(GEMINI) is False


def test_block_provider_uses_retry_after_or_default_cooldown():
    with patch("commonlib.cloud.cloud_rate_limit.time.time", return_value=100.0):
        block_provider(GROQ, 12)
        assert limits._blocked_until[GROQ] == 112.0
        block_provider(OPENROUTER, None)
        assert limits._blocked_until[OPENROUTER] == 100.0 + RATE_LIMIT_COOLDOWN_SECONDS


def test_retry_after_seconds_parses_header():
    response = MagicMock(headers={"Retry-After": "7"})
    assert retry_after_seconds(response) == 7.0
    assert retry_after_seconds(MagicMock(headers={})) is None
    assert retry_after_seconds(MagicMock(headers={"Retry-After": "soon"})) is None


@pytest.mark.parametrize("status,expected", [(429, True), (500, False), (None, False)])
def test_is_rate_limited_checks_response_status(status, expected):
    exc = MagicMock()
    exc.response = MagicMock(status_code=status) if status is not None else None
    assert is_rate_limited(exc) is expected
