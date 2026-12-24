import json
from datetime import datetime, timezone
from unittest.mock import patch

from repositories.dashboard_ollama_repository import DashboardOllamaRepository

DISPATCH = "ollama.dispatch"
RESPONSE = "ollama.response"


def _write(path, entries):
    path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8")


def _ts(offset_seconds=0):
    return datetime.fromtimestamp(datetime.now().timestamp() + offset_seconds, timezone.utc).isoformat()


def test_read_usage_tracks_servers_and_inflight_requests(tmp_path):
    log = tmp_path / "aiEnrichSkill.jsonl"
    _write(log, [
        {"timestamp": _ts(-20), "event": DISPATCH, "base_url": "http://host.docker.internal:11434/", "thread_id": 1},
        {"timestamp": _ts(-18), "event": DISPATCH, "base_url": "http://192.168.1.139:11434", "thread_id": 2},
        {"timestamp": _ts(-10), "event": RESPONSE, "base_url": "http://host.docker.internal:11434", "thread_id": 1},
    ])
    with patch("repositories.dashboard_ollama_repository.resolve_log_path", return_value=str(log)):
        usage = DashboardOllamaRepository().read_usage("aienrichskill", window_seconds=3600)
    assert usage["active"] == ["http://192.168.1.139:11434"]
    assert usage["lastServer"] == "http://192.168.1.139:11434"
    by_url = {server["url"]: server for server in usage["servers"]}
    assert by_url["http://host.docker.internal:11434"]["requests"] == 1
    assert by_url["http://host.docker.internal:11434"]["active"] is False
    assert by_url["http://192.168.1.139:11434"]["active"] is True
    assert by_url["http://192.168.1.139:11434"]["requests"] == 1


def test_read_usage_done_events_free_the_thread(tmp_path):
    log = tmp_path / "aiEnrich.jsonl"
    _write(log, [
        {"timestamp": _ts(-20), "event": DISPATCH, "base_url": "http://a:11434", "thread_id": 1},
        {"timestamp": _ts(-15), "event": "ollama.timeout", "base_url": "http://a:11434", "thread_id": 1},
        {"timestamp": _ts(-12), "event": DISPATCH, "base_url": "http://b:11434", "thread_id": 2},
        {"timestamp": _ts(-8), "event": "ollama.failed", "thread_id": 2},
    ])
    with patch("repositories.dashboard_ollama_repository.resolve_log_path", return_value=str(log)):
        usage = DashboardOllamaRepository().read_usage("aienrich")
    assert usage["active"] == []
    assert {server["url"]: server["requests"] for server in usage["servers"]} == {"http://a:11434": 1, "http://b:11434": 1}


def test_read_usage_filters_old_records_and_missing_log(tmp_path):
    log = tmp_path / "aiEnrich.jsonl"
    _write(log, [
        {"timestamp": "2020-01-01T00:00:00Z", "event": DISPATCH, "base_url": "http://old:11434", "thread_id": 1},
    ])
    with patch("repositories.dashboard_ollama_repository.resolve_log_path", return_value=str(log)):
        usage = DashboardOllamaRepository().read_usage("aienrich", window_seconds=60)
    assert usage == {"active": [], "servers": [], "lastServer": None, "lastUsedAt": None}
    with patch("repositories.dashboard_ollama_repository.resolve_log_path", return_value=str(tmp_path / "missing.jsonl")):
        assert DashboardOllamaRepository().read_usage("aienrich")["servers"] == []


def test_read_usage_ignores_malformed_lines(tmp_path):
    log = tmp_path / "aiEnrich.jsonl"
    log.write_text("not json\n" + json.dumps({"timestamp": _ts(), "event": "other.event", "base_url": "http://x:11434"}) + "\n", encoding="utf-8")
    with patch("repositories.dashboard_ollama_repository.resolve_log_path", return_value=str(log)):
        usage = DashboardOllamaRepository().read_usage("aienrich")
    assert usage["servers"] == []
