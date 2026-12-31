"""Export scrapping activity by site from the scrapper's JSONL logs.

The scrapper runs on the host and ships remote logs to the backend; both write to
the same ``scrapper.jsonl`` rotation set that ``keyword_stats`` reads. Additive
counts are exported as monotonic counters (so ``increase()`` reflects real
activity across log rotations), while window-only statistics (unique duplicate
IDs, max results per keyword) remain gauges over the retained log window.
"""
import json
from collections import defaultdict
from datetime import datetime
from threading import Lock

from prometheus_client import CollectorRegistry, Counter, Gauge, generate_latest

from commonlib.keyword_stats import _as_int, _event_date, log_paths

DEFAULT_SCRAPPER_LOG_DIR = "/logs/scrapper"
SITES = {"linkedin": "Linkedin", "infojobs": "Infojobs", "tecnoempleo": "Tecnoempleo", "glassdoor": "Glassdoor", "indeed": "Indeed"}
METRICS = {
    "inserted": ("scrapper_jobs_inserted_total", "Jobs inserted since backend start by site"),
    "duplicate": ("scrapper_jobs_duplicate_total", "Unique job IDs skipped as already in DB in the retained log window by site"),
    "duplicated_inserted": ("scrapper_jobs_duplicated_inserted_total", "Inserted jobs flagged as duplicates of an existing job since backend start by site"),
    "processed": ("scrapper_jobs_processed_total", "Jobs processed since backend start by site"),
    "found": ("scrapper_results_found_total", "Max reported search results per keyword by site"),
    "loaded": ("scrapper_results_loaded_total", "Results loaded since backend start by site"),
    "errors": ("scrapper_errors_total", "Error-level events since backend start by site"),
}
COUNTER_KEYS = frozenset({"inserted", "duplicated_inserted", "processed", "loaded", "errors"})
# Rotation renames files but keeps their first line, so keying counted lines by it avoids
# double-counting rotated events and keeps cumulative counters from dropping when files age out.
_STATE: dict[str, dict] = {}
_STATE_LOCK = Lock()


def _site_of(entry: dict, sites_by_thread: dict[str, str]) -> str | None:
    raw = str(entry.get("scrapper") or "").strip().lower().replace(" ", "")
    site = SITES.get(raw)
    tid = entry.get("thread_id")
    if tid is not None:
        key = str(tid)
        if site:
            sites_by_thread[key] = site
            return site
        return sites_by_thread.get(key)
    return site


def _timestamp(entry: dict) -> float:
    try:
        return datetime.fromisoformat(str(entry.get("timestamp") or "")).timestamp()
    except ValueError:
        return 0.0


def _new_stats() -> dict:
    return {"inserted": 0, "duplicate": set(), "duplicated_inserted": 0, "processed": 0, "found": {}, "loaded": 0, "errors": 0, "last_activity": 0.0}


def _accumulate(stats: dict, entry: dict) -> dict:
    """Update window stats and return cumulative counter increments for this event."""
    name = str(entry.get("event", ""))
    deltas: dict[str, int] = {}
    if name.endswith(".job.inserted"):
        stats["inserted"] += 1
        deltas["inserted"] = 1
    elif name.endswith(".job.already_exists"):
        if entry.get("job_id") is not None:
            stats["duplicate"].add(str(entry["job_id"]))
    elif name.endswith(".job.duplicated"):
        stats["duplicated_inserted"] += 1
        deltas["duplicated_inserted"] = 1
    elif name.endswith(".job.processing"):
        stats["processed"] += 1
        deltas["processed"] = 1
    elif name.endswith(".results_found"):
        keyword = str(entry.get("keyword") or entry.get("keywords") or "")
        stats["found"][keyword] = max(stats["found"].get(keyword, 0), _as_int(entry.get("total")))
    elif name == "scraper.results_loaded":
        loaded = _as_int(entry.get("loaded"))
        stats["loaded"] += loaded
        deltas["loaded"] = loaded
    if entry.get("level") == "error" or name.endswith("failed"):
        stats["errors"] += 1
        deltas["errors"] = 1
    return deltas


def _iter_entries(log_dir: str, counts: dict[str, int]):
    """Yield (file key, line index, record) oldest file first; record line counts per key."""
    for path in reversed(log_paths(log_dir)):
        key = None
        index = 0
        try:
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    if key is None:
                        key = line.strip()
                    try:
                        event = json.loads(line)
                    except (ValueError, TypeError):
                        continue
                    if isinstance(event, dict) and _event_date(event):
                        yield key, index, event
                    index += 1
        except OSError:
            continue
        if key is not None:
            counts[key] = index


def build_scrapper_metrics(log_dir: str = DEFAULT_SCRAPPER_LOG_DIR) -> bytes:
    registry = CollectorRegistry()
    metrics = {key: (Counter(name, desc, ["site"], registry=registry) if key in COUNTER_KEYS else Gauge(name, desc, ["site"], registry=registry))
               for key, (name, desc) in METRICS.items()}
    last_activity = Gauge("scrapper_last_activity_timestamp", "Unix timestamp of the most recent log event by site", ["site"], registry=registry)
    stats: dict[str, dict] = defaultdict(_new_stats)
    sites_by_thread: dict[str, str] = {}
    counts: dict[str, int] = {}
    with _STATE_LOCK:
        state = _STATE.setdefault(log_dir, {"seen": {}, "totals": {}})
        seen, totals = state["seen"], state["totals"]
        for key, index, entry in _iter_entries(log_dir, counts):
            site = _site_of(entry, sites_by_thread)
            if not site:
                continue
            stat = stats[site]
            ts = _timestamp(entry)
            if ts > stat["last_activity"]:
                stat["last_activity"] = ts
            deltas = _accumulate(stat, entry)
            if index >= seen.get(key, 0):
                site_totals = totals.setdefault(site, {})
                for metric_key, value in deltas.items():
                    site_totals[metric_key] = site_totals.get(metric_key, 0) + value
        for old_key in list(seen):
            if old_key not in counts:
                del seen[old_key]
        seen.update(counts)
        for site in sorted(set(stats) | set(totals)):
            stat = stats.get(site)
            site_totals = totals.get(site, {})
            for key, metric in metrics.items():
                if key in COUNTER_KEYS:
                    metric.labels(site=site).inc(site_totals.get(key, 0))
                elif stat is not None:
                    value = len(stat[key]) if key == "duplicate" else sum(stat[key].values()) if key == "found" else stat[key]
                    metric.labels(site=site).set(value)
            if stat and stat["last_activity"]:
                last_activity.labels(site=site).set(stat["last_activity"])
    return generate_latest(registry)
