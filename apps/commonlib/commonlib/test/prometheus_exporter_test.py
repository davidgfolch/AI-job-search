import json
from unittest.mock import patch, mock_open
from commonlib.prometheus_exporter import build_prometheus_metrics, build_log_metrics


def test_empty_snapshot():
    snapshot = {"modules": {}, "timestamp": "2024-01-01T00:00:00", "global": {"total_jobs": 0, "total_errors": 0}}
    result = build_prometheus_metrics(snapshot)
    assert isinstance(result, bytes)
    assert result == b""


def test_build_metrics_with_module_data():
    snapshot = {
        "modules": {
            "aiEnrichSkill": {
                "jobs_processed": 42, "jobs_succeeded": 40, "jobs_failed": 2,
                "total_duration": 840.0, "pending_jobs": 5,
                "cache_hits": 10, "cache_misses": 3,
                "p50": 18.5, "p90": 35.2, "p99": 60.1, "avg": 20.0,
                "last_processed_at": "2024-06-15T10:30:00",
            }
        },
        "global": {"total_jobs": 42, "total_errors": 2},
    }
    result = build_prometheus_metrics(snapshot)
    output = result.decode()

    assert 'ai_enrich_jobs_processed_total{module="aiEnrichSkill"} 42.0' in output
    assert 'ai_enrich_jobs_succeeded_total{module="aiEnrichSkill"} 40.0' in output
    assert 'ai_enrich_jobs_failed_total{module="aiEnrichSkill"} 2.0' in output
    assert 'ai_enrich_duration_seconds_total{module="aiEnrichSkill"} 840.0' in output
    assert 'ai_enrich_pending_jobs{module="aiEnrichSkill"} 5.0' in output
    assert 'ai_enrich_cache_hits_total{module="aiEnrichSkill"} 10.0' in output
    assert 'ai_enrich_cache_misses_total{module="aiEnrichSkill"} 3.0' in output
    assert 'ai_enrich_duration_seconds_p50{module="aiEnrichSkill"} 18.5' in output
    assert 'ai_enrich_duration_seconds_p90{module="aiEnrichSkill"} 35.2' in output
    assert 'ai_enrich_duration_seconds_p99{module="aiEnrichSkill"} 60.1' in output
    assert 'ai_enrich_duration_seconds_avg{module="aiEnrichSkill"} 20.0' in output
    assert 'ai_enrich_last_processed_timestamp{module="aiEnrichSkill"}' in output

    assert "ai_enrich_total_jobs 42.0" in output
    assert "ai_enrich_total_errors 2.0" in output
    assert "ai_enrich_modules_count 1.0" in output


def test_multiple_modules():
    snapshot = {
        "modules": {
            "mod_a": {
                "jobs_processed": 10, "jobs_succeeded": 8, "jobs_failed": 2,
                "total_duration": 100.0, "pending_jobs": 0,
                "cache_hits": 5, "cache_misses": 1,
                "p50": 10.0, "p90": 15.0, "p99": 20.0, "avg": 12.0,
            },
            "mod_b": {
                "jobs_processed": 5, "jobs_succeeded": 5, "jobs_failed": 0,
                "total_duration": 25.0, "pending_jobs": 2,
                "cache_hits": 0, "cache_misses": 0,
                "p50": 5.0, "p90": 7.0, "p99": 9.0, "avg": 5.0,
            },
        },
        "global": {"total_jobs": 15, "total_errors": 2},
    }
    result = build_prometheus_metrics(snapshot)
    output = result.decode()

    assert 'ai_enrich_jobs_processed_total{module="mod_a"} 10.0' in output
    assert 'ai_enrich_jobs_processed_total{module="mod_b"} 5.0' in output
    assert 'ai_enrich_pending_jobs{module="mod_b"} 2.0' in output
    assert "ai_enrich_modules_count 2.0" in output


def test_missing_optional_fields():
    snapshot = {
        "modules": {
            "minimal": {
                "jobs_processed": 1, "jobs_succeeded": 1, "jobs_failed": 0,
                "total_duration": 5.0, "pending_jobs": 0,
                "cache_hits": 0, "cache_misses": 0,
            }
        },
        "global": {"total_jobs": 1, "total_errors": 0},
    }
    result = build_prometheus_metrics(snapshot)
    output = result.decode()

    assert 'ai_enrich_jobs_processed_total{module="minimal"} 1.0' in output
    assert 'ai_enrich_duration_seconds_p50{module=' not in output
    assert 'ai_enrich_last_processed_timestamp{module=' not in output


def test_invalid_last_processed_timestamp():
    snapshot = {
        "modules": {
            "bad_ts": {
                "jobs_processed": 1, "jobs_succeeded": 1, "jobs_failed": 0,
                "total_duration": 5.0, "pending_jobs": 0,
                "cache_hits": 0, "cache_misses": 0,
                "last_processed_at": "not-a-valid-timestamp",
            }
        },
        "global": {"total_jobs": 1, "total_errors": 0},
    }
    result = build_prometheus_metrics(snapshot)
    output = result.decode()
    assert 'ai_enrich_last_processed_timestamp{' not in output


def test_build_log_metrics_no_files():
    with patch("os.path.isfile", return_value=False):
        result = build_log_metrics()
    assert isinstance(result, bytes)


def test_build_log_metrics_with_valid_entries():
    log_data = (
        '{"event": "job.result", "job_id": "job-1", "duration": 1.5}\n'
        '{"event": "job.result", "job_id": "job-2", "duration": 2.5}\n'
        '{"event": "other.event", "job_id": "job-3", "duration": 3.5}\n'
    )
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    output = result.decode()
    assert 'ai_enrich_job_duration_seconds{job_id="job-1",module="aiEnrich"} 1.5' in output
    assert 'ai_enrich_job_duration_seconds{job_id="job-3",module="aiEnrichSkill"}' not in output


def test_build_log_metrics_file_oserror():
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", side_effect=OSError("permission denied")):
        result = build_log_metrics()
    assert isinstance(result, bytes)


def test_build_log_metrics_invalid_json_lines():
    log_data = 'not json\n{"event": "job.result", "job_id": null, "duration": "abc"}\n'
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    assert isinstance(result, bytes)


def test_build_log_metrics_without_duration():
    log_data = '{"event": "job.result", "job_id": "job-1"}\n'
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    assert isinstance(result, bytes)


def test_build_log_metrics_survives_record_without_job_id():
    """aiEnrichSkill emits skill records; a foreign record must not 500 /metrics."""
    log_data = (
        '{"event": "job.result", "duration": 1.25, "skill": "Java", "success": true}\n'
        '{"event": "job.result", "job_id": "job-2", "duration": 2.5}\n'
    )
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    output = result.decode()
    assert 'ai_enrich_job_duration_seconds{job_id="job-2"' in output


def test_build_log_metrics_survives_null_job_id():
    log_data = '{"event": "job.result", "job_id": null, "duration": 4.0}\n'
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    assert 'ai_enrich_job_duration_seconds{' not in result.decode()


def test_build_log_metrics_survives_non_object_lines():
    log_data = '["a", "list"]\n"a bare string"\n42\n{"event": "job.result", "job_id": 7, "duration": 3}\n'
    with patch("os.path.isfile", return_value=True), \
         patch("builtins.open", mock_open(read_data=log_data)):
        result = build_log_metrics()
    assert 'ai_enrich_job_duration_seconds{job_id="7"' in result.decode()


def test_build_log_metrics_attributes_results_to_active_server(tmp_path):
    enrich = tmp_path / "aiEnrich.jsonl"
    skill = tmp_path / "aiEnrichSkill.jsonl"
    enrich.write_text("\n".join(json.dumps(e) for e in [
        {"event": "ollama.dispatch", "base_url": "http://host.docker.internal:11434", "thread_id": 1},
        {"event": "ollama.response", "base_url": "http://host.docker.internal:11434/", "thread_id": 1},
        {"event": "job.result", "job_id": "job-1", "duration": 12.5, "thread_id": 1},
    ]) + "\n", encoding="utf-8")
    skill.write_text("\n".join(json.dumps(e) for e in [
        {"event": "ollama.dispatch", "base_url": "http://192.168.1.139:11434", "thread_id": 2},
        {"event": "skill.result", "skill": "Java", "duration": 7.5, "thread_id": 2},
    ]) + "\n", encoding="utf-8")
    with patch("commonlib.prometheus_exporter.resolve_read_path", side_effect=lambda source: str(enrich if source.endswith("aiEnrich.jsonl") else skill)):
        output = build_log_metrics().decode()
    assert 'ai_enrich_server_duration_seconds{item="job-1",module="aiEnrich",server="http://host.docker.internal:11434"} 12.5' in output
    assert 'ai_enrich_server_duration_seconds{item="Java",module="aiEnrichSkill",server="http://192.168.1.139:11434"} 7.5' in output
