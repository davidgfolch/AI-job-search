import json

import pytest

from commonlib.scrapper_metrics import build_scrapper_metrics


def _write_log(path, entries):
    path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")


def _entry(event, **kwargs):
    return {"event": event, "timestamp": "2026-12-30T12:00:00Z", **kwargs}


def test_missing_log_dir_exports_no_site_series(tmp_path):
    output = build_scrapper_metrics(str(tmp_path / "missing")).decode()
    assert "scrapper_jobs_inserted_total{" not in output


def test_counts_by_site_normalize_case(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("linkedin.job.inserted", scrapper="Linkedin"),
        _entry("linkedin.job.inserted", scrapper="LINKEDIN"),
        _entry("indeed.job.inserted", scrapper="Indeed"),
        _entry("scraper.job.already_exists", scrapper="Linkedin", job_id=1),
        _entry("linkedin.job.processing", scrapper="Linkedin"),
        _entry("scraper.results_loaded", scrapper="Linkedin", loaded=61),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_jobs_inserted_total{site="Linkedin"} 2.0' in output
    assert 'scrapper_jobs_inserted_total{site="Indeed"} 1.0' in output
    assert 'scrapper_jobs_duplicate_total{site="Linkedin"} 1.0' in output
    assert 'scrapper_jobs_processed_total{site="Linkedin"} 1.0' in output
    assert 'scrapper_results_loaded_total{site="Linkedin"} 61.0' in output


@pytest.mark.parametrize("event,expected_metric", [
    ("linkedin.job.duplicated", "scrapper_jobs_duplicated_inserted_total"),
    ("tecnoempleo.job.already_exists", "scrapper_jobs_duplicate_total"),
    ("infojobs.job.inserted", "scrapper_jobs_inserted_total"),
    ("indeed.scrapling.job.validation_failed", "scrapper_errors_total"),
    ("scheduler.preload_failed_skip", "scrapper_errors_total"),
])
def test_event_classification(tmp_path, event, expected_metric):
    level = "error" if expected_metric == "scrapper_errors_total" else "info"
    _write_log(tmp_path / "scrapper.jsonl", [_entry(event, scrapper="Infojobs", level=level, job_id=7)])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert f'{expected_metric}{{site="Infojobs"}} 1.0' in output


def test_duplicate_counts_unique_job_ids_only(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("scraper.job.already_exists", scrapper="Linkedin", keyword="Java", job_id=42),
        _entry("linkedin.job.already_exists", scrapper="Linkedin", keyword="Python", job_id=42),
        _entry("linkedin.job.already_exists", scrapper="Linkedin", keyword="Java", job_id=43),
        _entry("linkedin.job.duplicated", scrapper="Linkedin", job_id=99, duplicated_id=1),
        _entry("linkedin.job.inserted", scrapper="Linkedin", job_id=99),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_jobs_duplicate_total{site="Linkedin"} 2.0' in output
    assert 'scrapper_jobs_duplicated_inserted_total{site="Linkedin"} 1.0' in output


def test_results_found_uses_max_per_keyword(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("linkedin.results_found", scrapper="Linkedin", keyword="Java", total=99),
        _entry("linkedin.results_found", scrapper="Linkedin", keyword="Java", total=80),
        _entry("indeed.results_found", scrapper="Indeed", keyword="Python", total="1,234"),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_results_found_total{site="Linkedin"} 99.0' in output
    assert 'scrapper_results_found_total{site="Indeed"} 1234.0' in output


def test_attributes_thread_only_events_to_last_site(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("linkedin.search.started", scrapper="Linkedin", thread_id=7),
        _entry("retry.attempt", thread_id=7, level="warning"),
        _entry("job.field_invalid", thread_id=7, level="error"),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_errors_total{site="Linkedin"} 1.0' in output


def test_reads_rotations_and_reports_last_activity(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl.1", [
        {"event": "linkedin.job.inserted", "scrapper": "Linkedin", "timestamp": "2026-12-29T12:00:00Z"},
    ])
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("indeed.job.inserted", scrapper="Indeed", timestamp="2026-12-30T12:00:00Z"),
        _entry("bad.event", scrapper="Indeed", timestamp="not-a-date"),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_jobs_inserted_total{site="Linkedin"} 1.0' in output
    assert 'scrapper_jobs_inserted_total{site="Indeed"} 1.0' in output
    assert 'scrapper_last_activity_timestamp{site="Indeed"}' in output


def test_ignores_unknown_test_sites_and_normalizes_aliases(tmp_path):
    _write_log(tmp_path / "scrapper.jsonl", [
        _entry("infojobs.job.inserted", scrapper="Info jobs"),
        _entry("linkedin.job.inserted", scrapper="Stub"),
        _entry("indeed.job.inserted", scrapper="Testscrapper"),
    ])
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert 'scrapper_jobs_inserted_total{site="Infojobs"} 1.0' in output
    assert 'scrapper_jobs_inserted_total{site="Stub"}' not in output
    assert 'scrapper_jobs_inserted_total{site="Testscrapper"}' not in output


def test_ignores_invalid_lines_and_missing_site(tmp_path):
    (tmp_path / "scrapper.jsonl").write_text(
        'not json\n["list"]\n{"event": "linkedin.job.inserted", "timestamp": "2026-12-30T12:00:00Z"}\n',
        encoding="utf-8",
    )
    output = build_scrapper_metrics(str(tmp_path)).decode()
    assert "scrapper_jobs_inserted_total{" not in output


def _sample(output, metric, site="Linkedin"):
    prefix = f'{metric}{{site="{site}"}} '
    for line in output.splitlines():
        if line.startswith(prefix):
            return float(line[len(prefix):])
    return None


def _rotate(tmp_path, entries):
    for i in range(5, 0, -1):
        src = tmp_path / ("scrapper.jsonl" if i == 1 else f"scrapper.jsonl.{i - 1}")
        if src.exists():
            src.replace(tmp_path / f"scrapper.jsonl.{i}")
    _write_log(tmp_path / "scrapper.jsonl", entries)


@pytest.mark.parametrize("event,extra,metric", [
    ("linkedin.job.inserted", {}, "scrapper_jobs_inserted_total"),
    ("linkedin.job.duplicated", {}, "scrapper_jobs_duplicated_inserted_total"),
    ("linkedin.job.processing", {}, "scrapper_jobs_processed_total"),
    ("scraper.results_loaded", {"loaded": 5}, "scrapper_results_loaded_total"),
    ("linkedin.job.failed", {"level": "error"}, "scrapper_errors_total"),
])
def test_counters_are_monotonic_across_rotations(tmp_path, event, extra, metric):
    log_dir = str(tmp_path)
    increment = extra.get("loaded", 1)
    _rotate(tmp_path, [_entry(event, scrapper="Linkedin", timestamp="2026-12-30T12:00:00Z", **extra)])
    first = build_scrapper_metrics(log_dir).decode()
    assert _sample(first, metric) == increment
    assert _sample(build_scrapper_metrics(log_dir).decode(), metric) == increment
    for n in range(7):
        ts = f"2026-12-30T12:00:{n + 1:02d}Z"
        _rotate(tmp_path, [_entry(event, scrapper="Linkedin", timestamp=ts, **extra)])
        assert _sample(build_scrapper_metrics(log_dir).decode(), metric) == increment * (2 + n)
