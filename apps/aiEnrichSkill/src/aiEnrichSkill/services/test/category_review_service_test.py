from unittest.mock import MagicMock, patch

from ..category_review_service import enrich_skill_categories, review_skill_category


@patch("aiEnrichSkill.services.category_review_service.generate_category_review", return_value="Framework, AI")
@patch("aiEnrichSkill.services.category_review_service.fetch_skill_context_safe", return_value="Job context")
def test_review_skill_category_saves_changed_category(_context, mock_generate):
    repository = MagicMock()
    repository.fetch_skill_category_input.return_value = ("Ragas", "", "Eval framework")
    repository.fetch_categories.return_value = ["Framework", "AI"]
    assert review_skill_category(repository, "Ragas") == "Framework, AI"
    repository.save_category.assert_called_once_with("Ragas", "Framework, AI")
    assert mock_generate.call_args[0][:3] == ("Ragas", "", "Eval framework")


@patch("aiEnrichSkill.services.category_review_service.generate_category_review", return_value="Framework, AI")
@patch("aiEnrichSkill.services.category_review_service.fetch_skill_context_safe", return_value="")
def test_review_skill_category_skips_save_when_unchanged(_context, _generate):
    repository = MagicMock()
    repository.fetch_skill_category_input.return_value = ("Ragas", "Framework, AI", "Eval")
    repository.fetch_categories.return_value = []
    assert review_skill_category(repository, "Ragas") == "Framework, AI"
    repository.save_category.assert_not_called()


@patch("aiEnrichSkill.services.category_review_service.get_category_review_batch", return_value=1)
@patch("aiEnrichSkill.services.category_review_service.get_backend", return_value="ollama")
@patch("aiEnrichSkill.services.category_review_service.request_slot")
@patch("aiEnrichSkill.services.category_review_service.review_skill_category", return_value="AI, Testing")
def test_enrich_skill_categories_saves_when_idle(mock_review, _slot, _backend, _batch):
    repository = MagicMock()
    repository.fetch_pending_category_review_names.return_value = ["Ragas", "Rao"]
    repository.has_pending_enrichment.return_value = False
    slot = MagicMock()
    slot.__enter__.return_value = True
    _slot.return_value = slot
    scheduler = MagicMock()
    scheduler.should_skip.return_value = False
    assert enrich_skill_categories(repository, scheduler=scheduler) == 1
    mock_review.assert_called_once_with(repository, "Ragas", None)
    scheduler.note_success.assert_called_once()


@patch("aiEnrichSkill.services.category_review_service.get_category_review_batch", return_value=1)
@patch("aiEnrichSkill.services.category_review_service.get_backend", return_value="huggingface")
@patch("aiEnrichSkill.services.category_review_service.request_slot")
@patch("aiEnrichSkill.services.category_review_service.review_skill_category", return_value="")
def test_enrich_skill_categories_huggingface_yields_when_preempted(mock_review, slot, _backend, _batch):
    slot.return_value.__enter__.return_value = True
    repository = MagicMock()
    repository.fetch_pending_category_review_names.return_value = ["Ragas"]
    repository.has_pending_enrichment.side_effect = [False, True]
    scheduler = MagicMock()
    scheduler.should_skip.return_value = False
    assert enrich_skill_categories(repository, scheduler=scheduler) == 0
    assert mock_review.call_args.kwargs["should_stop_fn"] == repository.has_pending_enrichment
    scheduler.note_failed_skill.assert_not_called()
    scheduler.note_stopped.assert_called()


@patch("aiEnrichSkill.services.category_review_service.get_category_review_batch", return_value=1)
@patch("aiEnrichSkill.services.category_review_service.get_backend", return_value="ollama")
@patch("aiEnrichSkill.services.category_review_service.review_skill_category")
def test_enrich_skill_categories_yields_to_priority_work(mock_review, _backend, _batch):
    repository = MagicMock()
    repository.fetch_pending_category_review_names.return_value = ["Ragas"]
    repository.has_pending_enrichment.return_value = True
    scheduler = MagicMock()
    scheduler.should_skip.return_value = False
    assert enrich_skill_categories(repository, scheduler=scheduler) == 0
    mock_review.assert_not_called()
    scheduler.note_stopped.assert_called()
