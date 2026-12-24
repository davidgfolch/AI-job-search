from structlog.testing import capture_logs
from unittest.mock import patch, MagicMock

from commonlib.ai.ai_helpers import NO_DESCRIPTION_REASON
from ..hf_enrichment import _enrich_huggingface
from .enrichment_service_fixtures import assert_failure_metric, run_process_skill_batch


def _make_repository(names, requested=None):
    repository = MagicMock()
    repository.fetch_requested_skill_names.return_value = requested or []
    repository.fetch_all_requested_skill_names.return_value = requested or []
    repository.fetch_pending_skill_names.return_value = names
    return repository


@patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={})
@patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10)
@patch("aiEnrichSkill.llm.llm_client.get_pipeline")
@patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch")
def test_enrich_huggingface_batches_all_skills(mock_process_batch, mock_pipeline, _mock_batch_size, _mock_hardware):
    repository = _make_repository(["Python", "Docker"])
    mock_pipeline.return_value = MagicMock()
    mock_process_batch.return_value = 2
    assert _enrich_huggingface(repository, fetch_names_fn=repository.fetch_pending_skill_names) == 2


def test_enrich_huggingface_processes_only_requested_skills():
    repository = _make_repository(["Auto Skill"], requested=["Eclipse RCP"])
    with patch("aiEnrichSkill.llm.llm_client.get_pipeline", return_value=MagicMock()), \
         patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10), \
         patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={}), \
         patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch", return_value=1) as mock_batch:
        assert _enrich_huggingface(repository) == 1
    repository.fetch_pending_skill_names.assert_not_called()
    batch_items = mock_batch.call_args[0][2]
    assert batch_items == [{"name": "Eclipse RCP"}]


def test_enrich_huggingface_restarts_with_new_request_after_preemption():
    repository = MagicMock()
    repository.fetch_requested_skill_names.side_effect = [["Old"], ["Eclipse RCP"]]
    repository.fetch_all_requested_skill_names.side_effect = [[], ["Eclipse RCP"], ["Eclipse RCP"], ["Eclipse RCP"]]
    with patch("aiEnrichSkill.llm.llm_client.get_pipeline", return_value=MagicMock()), \
         patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10), \
         patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={}), \
         patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch", side_effect=[0, 1]) as mock_batch:
        assert _enrich_huggingface(repository) == 1
    assert mock_batch.call_count == 2
    assert mock_batch.call_args_list[1][0][2] == [{"name": "Eclipse RCP"}]


def test_enrich_huggingface_priority_processes_only_newest_one_at_a_time():
    repository = _make_repository(["Auto"], requested=["Newest", "Older"])
    with patch("aiEnrichSkill.llm.llm_client.get_pipeline", return_value=MagicMock()), \
         patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10), \
         patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={}), \
         patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch", return_value=1) as mock_batch:
        assert _enrich_huggingface(repository) == 1
    assert mock_batch.call_count == 1
    assert mock_batch.call_args[0][2] == [{"name": "Newest"}]


def test_enrich_huggingface_no_skills():
    repository = _make_repository([])
    with capture_logs() as records:
        result = _enrich_huggingface(repository)
    assert result == 0
    skipped = [r for r in records if r["event"] == "jobs.skipped"]
    assert len(skipped) == 1
    assert skipped[0]["message"] == "No skills pending."
    assert skipped[0]["reason"] == "no_pending_skills"
    assert skipped[0]["limit"]


def test_enrich_huggingface_tier1_only_requested_like_ollama():
    repository = _make_repository(["Auto Skill"], requested=[])
    assert _enrich_huggingface(repository) == 0
    repository.fetch_pending_skill_names.assert_not_called()


@patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={})
@patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10)
@patch("aiEnrichSkill.services.hf_enrichment.collector")
@patch("aiEnrichSkill.llm.llm_client.get_pipeline")
@patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch")
def test_enrich_huggingface_sets_pending(mock_process_batch, mock_pipeline, mock_collector, _mock_batch_size, _mock_hardware):
    repository = _make_repository(["Python", "Docker"])
    mock_pipeline.return_value = MagicMock()
    mock_process_batch.return_value = 2
    _enrich_huggingface(repository, fetch_names_fn=repository.fetch_pending_skill_names)
    mock_collector.set_pending.assert_called_once_with("aiEnrichSkill", 2)


@patch("aiEnrichSkill.services.hf_enrichment.validate_learning_paths", return_value=[])
@patch("aiEnrichSkill.services.hf_enrichment.collector")
@patch("aiEnrichSkill.llm.llm_utils.process_batch")
def test_process_skill_batch_on_success_records_metric_failure(mock_process_batch, mock_collector, _mock_validate):
    captured = run_process_skill_batch(mock_process_batch)
    captured["on_success"]({"name": "Python"}, "")
    assert_failure_metric(mock_collector, check_duration=True)
    captured["repository"].fail_skill.assert_called_once_with("Python", NO_DESCRIPTION_REASON)


@patch("aiEnrichSkill.services.hf_enrichment.validate_learning_paths", return_value=[])
@patch("aiEnrichSkill.services.hf_enrichment.collector")
@patch("aiEnrichSkill.llm.llm_utils.process_batch")
def test_process_skill_batch_on_success_with_valid_result(mock_process_batch, mock_collector, _mock_validate):
    captured = run_process_skill_batch(mock_process_batch)
    captured["on_success"]({"name": "Python"}, "**Summary**: Language. **Category**: Programming")
    assert mock_collector.record_job.call_args[0][2] is True


@patch("aiEnrichSkill.services.hf_enrichment.validate_learning_paths", return_value=["https://docs.python.org/"])
@patch("aiEnrichSkill.services.hf_enrichment.collector")
@patch("aiEnrichSkill.llm.llm_utils.process_batch")
def test_process_skill_batch_persists_validated_learning_path(mock_process_batch, _mock_collector, _mock_validate):
    captured = run_process_skill_batch(mock_process_batch)
    output = "**Summary**: Language.\n**Category**: Programming\n**Learning Path**:\n- https://docs.python.org/"
    captured["on_success"]({"name": "Python"}, output)
    args = captured["repository"].save_skill_result.call_args[0]
    assert args[0] == "Python"
    assert args[3] == ["https://docs.python.org/"]


@patch("aiEnrichSkill.services.hf_enrichment.collector")
@patch("aiEnrichSkill.llm.llm_utils.process_batch")
def test_process_skill_batch_on_error_records_metric(mock_process_batch, mock_collector):
    captured = run_process_skill_batch(mock_process_batch)
    captured["on_error"]({"name": "Python"}, Exception("timeout"))
    assert_failure_metric(mock_collector, check_duration=True)
    mock_collector.record_error.assert_called_once_with("aiEnrichSkill", "timeout")
    captured["repository"].fail_skill.assert_called_once_with("Python", "timeout")


def test_enrich_huggingface_stops_when_unverified_backlog_appears():
    repository = MagicMock()
    repository.fetch_auto_pending_skill_names.side_effect = [["Old"], []]
    repository.has_unverified_skills.side_effect = [False, True]
    with patch("aiEnrichSkill.llm.llm_client.get_pipeline", return_value=MagicMock()), \
         patch("aiEnrichSkill.services.hf_enrichment.get_batch_size", return_value=10), \
         patch("aiEnrichSkill.services.hf_enrichment.hardware_info", return_value={}), \
         patch("aiEnrichSkill.services.hf_enrichment._process_skill_batch", return_value=1) as mock_batch:
        assert _enrich_huggingface(repository, fetch_names_fn=repository.fetch_auto_pending_skill_names, should_stop_fn=repository.has_unverified_skills) == 1
    assert mock_batch.call_count == 1
