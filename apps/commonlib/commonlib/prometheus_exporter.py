import json
from collections import deque
from datetime import datetime

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from commonlib.log.log_writer import resolve_read_path

LOG_SOURCES = {
    "aiEnrich": "/logs/aienrich/aiEnrich.jsonl",
    "aiEnrichSkill": "/logs/aienrichskill/aiEnrichSkill.jsonl",
}
MAX_LOG_ENTRIES = 50
MAX_LOG_LINES = 1000
SERVER_EVENTS = {"ollama.dispatch", "ollama.response"}
RESULT_EVENTS = {"job.result", "skill.result"}


def build_prometheus_metrics(snapshot: dict) -> bytes:
    registry = CollectorRegistry()
    modules = snapshot.get("modules", {})
    if not modules:
        return b""

    jobs_total = Gauge("ai_enrich_jobs_processed_total", "Total jobs processed", ["module"], registry=registry)
    jobs_ok = Gauge("ai_enrich_jobs_succeeded_total", "Total jobs succeeded", ["module"], registry=registry)
    jobs_fail = Gauge("ai_enrich_jobs_failed_total", "Total jobs failed", ["module"], registry=registry)
    dur_total = Gauge("ai_enrich_duration_seconds_total", "Sum of all job durations", ["module"], registry=registry)
    dur_p50 = Gauge("ai_enrich_duration_seconds_p50", "Duration p50 percentile", ["module"], registry=registry)
    dur_p90 = Gauge("ai_enrich_duration_seconds_p90", "Duration p90 percentile", ["module"], registry=registry)
    dur_p99 = Gauge("ai_enrich_duration_seconds_p99", "Duration p99 percentile", ["module"], registry=registry)
    dur_avg = Gauge("ai_enrich_duration_seconds_avg", "Duration avg", ["module"], registry=registry)
    cache_hits = Gauge("ai_enrich_cache_hits_total", "Total cache hits", ["module"], registry=registry)
    cache_misses = Gauge("ai_enrich_cache_misses_total", "Total cache misses", ["module"], registry=registry)
    pending = Gauge("ai_enrich_pending_jobs", "Currently pending jobs", ["module"], registry=registry)
    last_ts = Gauge("ai_enrich_last_processed_timestamp", "Last job processed timestamp", ["module"], registry=registry)
    backend_unreachable = Gauge("ai_enrich_backend_unreachable_total", "Total backend unreachable events", ["module"], registry=registry)
    g_total_jobs = Gauge("ai_enrich_total_jobs", "Total jobs across all modules", registry=registry)
    g_total_err = Gauge("ai_enrich_total_errors", "Total errors across all modules", registry=registry)
    g_modules = Gauge("ai_enrich_modules_count", "Number of modules reporting", registry=registry)

    for name, data in modules.items():
        jobs_total.labels(module=name).set(data.get("jobs_processed", 0))
        jobs_ok.labels(module=name).set(data.get("jobs_succeeded", 0))
        jobs_fail.labels(module=name).set(data.get("jobs_failed", 0))
        dur_total.labels(module=name).set(data.get("total_duration", 0))
        if "p50" in data:
            dur_p50.labels(module=name).set(data["p50"])
        if "p90" in data:
            dur_p90.labels(module=name).set(data["p90"])
        if "p99" in data:
            dur_p99.labels(module=name).set(data["p99"])
        if "avg" in data:
            dur_avg.labels(module=name).set(data["avg"])
        cache_hits.labels(module=name).set(data.get("cache_hits", 0))
        cache_misses.labels(module=name).set(data.get("cache_misses", 0))
        pending.labels(module=name).set(data.get("pending_jobs", 0))
        backend_unreachable.labels(module=name).set(data.get("backend_unreachable", 0))
        last_processed = data.get("last_processed_at")
        if last_processed:
            try:
                ts = datetime.fromisoformat(last_processed).timestamp()
                last_ts.labels(module=name).set(ts)
            except ValueError:
                pass

    total_global = snapshot.get("global", {})
    g_total_jobs.set(total_global.get("total_jobs", 0))
    g_total_err.set(total_global.get("total_errors", 0))
    g_modules.set(len(modules))

    return generate_latest(registry)


def _result_server(entry: dict, servers_by_thread: dict[str, str]) -> str | None:
    server = entry.get("server") or entry.get("base_url")
    if not server:
        tid = entry.get("thread_id")
        server = servers_by_thread.get(str(tid)) if tid is not None else None
    return str(server).rstrip("/") if server else None


def build_log_metrics() -> bytes:
    registry = CollectorRegistry()
    gauge = Gauge(
        "ai_enrich_job_duration_seconds",
        "Per-job enrichment duration in seconds, sourced from JSONL log files",
        ["module", "job_id"],
        registry=registry,
    )
    server_gauge = Gauge(
        "ai_enrich_server_duration_seconds",
        "Per-result enrichment duration in seconds by active Ollama server, sourced from JSONL log files",
        ["module", "server", "item"],
        registry=registry,
    )

    for module, source in LOG_SOURCES.items():
        path = resolve_read_path(source)
        if not path:
            continue
        try:
            with open(path) as f:
                lines = deque(f, MAX_LOG_LINES)
        except OSError:
            continue
        servers_by_thread: dict[str, str] = {}
        results = deque(maxlen=MAX_LOG_ENTRIES)
        for line in lines:
            try:
                entry = json.loads(line)
                if not isinstance(entry, dict):
                    continue
                event = entry.get("event")
                tid = entry.get("thread_id")
                if event in SERVER_EVENTS:
                    url = str(entry.get("base_url") or "").rstrip("/")
                    if url and tid is not None:
                        servers_by_thread[str(tid)] = url
                    continue
                if event not in RESULT_EVENTS or entry.get("duration") is None:
                    continue
                item = entry.get("job_id") if event == "job.result" else entry.get("skill")
                if item is None:
                    continue
                results.append((event, entry, _result_server(entry, servers_by_thread)))
            except (json.JSONDecodeError, ValueError, TypeError, KeyError, AttributeError):
                continue
        for event, entry, server in results:
            try:
                duration = float(entry["duration"])
                if event == "job.result" and entry.get("job_id") is not None:
                    gauge.labels(module=module, job_id=str(entry["job_id"])).set(duration)
                if server:
                    item = entry.get("job_id") if event == "job.result" else entry.get("skill")
                    server_gauge.labels(module=module, server=server, item=str(item)).set(duration)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue

    return generate_latest(registry)
