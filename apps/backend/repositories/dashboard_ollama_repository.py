import json
from collections import deque
from datetime import datetime

from commonlib.observability import get_logger
from repositories.dashboard_repository import resolve_log_path

logger = get_logger("backend.repositories.dashboard_ollama_repository")
MAX_USAGE_LINES = 5000
DISPATCH_EVENT = "ollama.dispatch"
DONE_EVENTS = {"ollama.response", "ollama.timeout", "ollama.failed"}


def _within(timestamp: str, now: datetime, window_seconds: int | None) -> bool:
    if not timestamp or window_seconds is None:
        return True
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return True
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return (now - dt).total_seconds() <= window_seconds


class DashboardOllamaRepository:
    """Read per-module Ollama server usage from the app JSONL logs."""

    def read_usage(self, module: str, window_seconds: int | None = None) -> dict:
        result = {"active": [], "servers": [], "lastServer": None, "lastUsedAt": None}
        path = resolve_log_path(module)
        if not path:
            return result
        try:
            with open(path) as f:
                lines = deque(f, MAX_USAGE_LINES)
        except OSError as e:
            logger.debug("logs.read_failed", error=str(e), source_module=module, source="ollama_usage")
            return result
        now = datetime.now()
        servers: dict[str, dict] = {}
        active: dict[str, str] = {}
        last_ts, last_url = None, None
        for line in lines:
            try:
                entry = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            event = entry.get("event", "")
            if event != DISPATCH_EVENT and event not in DONE_EVENTS:
                continue
            ts = entry.get("timestamp", "")
            if not _within(ts, now, window_seconds):
                continue
            url = (entry.get("base_url") or "").rstrip("/")
            tid = entry.get("thread_id")
            key = str(tid) if tid is not None else url
            if event == DISPATCH_EVENT:
                if not url:
                    continue
                active[key] = url
                rec = servers.setdefault(url, {"url": url, "requests": 0, "active": False, "lastUsedAt": None})
                rec["requests"] += 1
                rec["lastUsedAt"] = ts
                if last_ts is None or ts >= last_ts:
                    last_ts, last_url = ts, url
            else:
                active.pop(key, None)
        for url in active.values():
            rec = servers.setdefault(url, {"url": url, "requests": 0, "active": False, "lastUsedAt": None})
            rec["active"] = True
        result["active"] = sorted(set(active.values()))
        result["servers"] = sorted(servers.values(), key=lambda s: (s["lastUsedAt"] or "", s["url"]), reverse=True)
        result["lastServer"] = last_url
        result["lastUsedAt"] = last_ts
        return result
