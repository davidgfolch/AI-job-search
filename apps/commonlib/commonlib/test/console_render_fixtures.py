"""Fixtures and readers shared by console_render_test."""

import json

import pytest

from commonlib import console_render, observability

@pytest.fixture
def console(tmp_path, monkeypatch):
    """Redirect the JSONL output, reset the app name and the console mode."""
    target = tmp_path / "logs"
    monkeypatch.setenv("COMMONLIB_LOG_DIR", str(target))
    monkeypatch.delenv("COMMONLIB_LOG_CONSOLE_MODE", raising=False)
    monkeypatch.delenv("COMMONLIB_LOG_COLOR", raising=False)
    observability._app_name = None
    console_render.set_console_mode(None)
    yield target
    observability._app_name = None
    console_render.set_console_mode(None)


def _events(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]
