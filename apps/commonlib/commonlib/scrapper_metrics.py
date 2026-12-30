"""Export scrapping activity by site from the scrapper's JSONL logs.

The scrapper runs on the host and ships remote logs to the backend; both write to
the same ``scrapper.jsonl`` rotation set that ``keyword_stats`` reads. This module
turns those events into per-site Prometheus gauges for ``/api/metrics``.
"""
from collections import defaultdict
from datetime import datetime

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from commonlib.keyword_stats import _as_int, read_events

DEFAULT_SCRAPPER_LOG_DIR = "/logs/scrapper"
SITES = {"linkedin": "Linkedin", "infojobs": "Infojobs", "tecnoempleo": "Tecnoempleo", "glassdoor": "Glassdoor", "indeed": "Indeed"}
METRICS = {
    "inserted": ("scrapper_jobs_inserted_total", "Jobs inserted in the retained log window by site"),
    "duplicate": ("scrapper_jobs_duplicate_total", "Unique job IDs skipped as already in DB in the retained log window by site"),
    "duplicated_inserted": ("scrapper_jobs_duplicated_inserted_total", "Inserted jobs flagged as duplicates of an existing job by site"),
    "processed": ("scrapper_jobs_processed_total", "Jobs processed by site"),
    "found": ("scrapper_results_found_total", "Max reported search results per keyword by site"),
    "loaded": ("scrapper_results_loaded_total", "Results loaded by site"),
    "errors": ("scrapper_errors_total", "Error-level events by site"),
}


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


def _accumulate(stats: dict, entry: dict) -> None:
    name = str(entry.get("event", ""))
    if name.endswith(".job.inserted"):
        stats["inserted"] += 1
    elif name.endswith(".job.already_exists"):
        if entry.get("job_id") is not None:
            stats["duplicate"].add(str(entry["job_id"]))
    elif name.endswith(".job.duplicated"):
        stats["duplicated_inserted"] += 1
    elif name.endswith(".job.processing"):
        stats["processed"] += 1
    elif name.endswith(".results_found"):
        keyword = str(entry.get("keyword") or entry.get("keywords") or "")
        stats["found"][keyword] = max(stats["found"].get(keyword, 0), _as_int(entry.get("total")))
    elif name == "scraper.results_loaded":
        stats["loaded"] += _as_int(entry.get("loaded"))
    if entry.get("level") == "error" or name.endswith("failed"):
        stats["errors"] += 1


def build_scrapper_metrics(log_dir: str = DEFAULT_SCRAPPER_LOG_DIR) -> bytes:
    registry = CollectorRegistry()
    gauges = {key: Gauge(name, desc, ["site"], registry=registry) for key, (name, desc) in METRICS.items()}
    last_activity = Gauge("scrapper_last_activity_timestamp", "Unix timestamp of the most recent log event by site", ["site"], registry=registry)
    stats: dict[str, dict] = defaultdict(_new_stats)
    sites_by_thread: dict[str, str] = {}
    for entry in read_events(log_dir):
        site = _site_of(entry, sites_by_thread)
        if not site:
            continue
        stat = stats[site]
        ts = _timestamp(entry)
        if ts > stat["last_activity"]:
            stat["last_activity"] = ts
        _accumulate(stat, entry)
    for site, stat in sorted(stats.items()):
        for key, gauge in gauges.items():
            value = len(stat[key]) if key == "duplicate" else sum(stat[key].values()) if key == "found" else stat[key]
            gauge.labels(site=site).set(value)
        if stat["last_activity"]:
            last_activity.labels(site=site).set(stat["last_activity"])
    return generate_latest(registry)
