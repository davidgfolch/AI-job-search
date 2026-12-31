from unittest.mock import patch, MagicMock
from prometheus_client import CONTENT_TYPE_LATEST

import api.metrics as metrics_module


def test_get_prometheus_metrics(client):
    metrics_module.reset_cache()
    mock_collector = MagicMock()
    mock_collector.get_snapshot.return_value = {"job_count": 5}
    mock_prom_data = b"# HELP job_count Total jobs\n# TYPE job_count gauge\njob_count 5"
    mock_log_data = b"# HELP log_errors Total errors\n# TYPE log_errors gauge\nlog_errors 0"
    mock_scrapper_data = b'# HELP scrapper_jobs_inserted_total Jobs inserted\n# TYPE scrapper_jobs_inserted_total gauge\nscrapper_jobs_inserted_total{site="Linkedin"} 3'

    with patch("api.metrics.MetricsCollector", return_value=mock_collector):
        with patch("api.metrics.build_prometheus_metrics", return_value=mock_prom_data):
            with patch("api.metrics.build_log_metrics", return_value=mock_log_data):
                with patch("api.metrics.build_scrapper_metrics", return_value=mock_scrapper_data):
                    response = client.get("/api/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"] == CONTENT_TYPE_LATEST
    assert response.content == mock_prom_data + b"\n" + mock_log_data + b"\n" + mock_scrapper_data


def test_get_prometheus_metrics_serves_repeated_scrapes_from_cache(client):
    metrics_module.reset_cache()
    mock_collector = MagicMock()
    mock_collector.get_snapshot.return_value = {"job_count": 5}

    with patch("api.metrics.MetricsCollector", return_value=mock_collector):
        with patch("api.metrics.build_prometheus_metrics", return_value=b"prom"):
            with patch("api.metrics.build_log_metrics", return_value=b"logs"):
                with patch("api.metrics.build_scrapper_metrics", return_value=b"scrapper"):
                    first = client.get("/api/metrics")
                    second = client.get("/api/metrics")

    assert first.content == second.content == b"prom\nlogs\nscrapper"
    assert mock_collector.reload.call_count == 1
