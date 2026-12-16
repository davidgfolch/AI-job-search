from unittest.mock import MagicMock, patch

from ..duplicate_review_service import review_duplicate_skills


@patch("aiEnrichSkill.services.duplicate_review_service.get_backend", return_value="ollama")
@patch("aiEnrichSkill.services.duplicate_review_service.get_dedup_max_names", return_value=50)
@patch("aiEnrichSkill.services.duplicate_review_service.get_dedup_batch", return_value=10)
@patch("aiEnrichSkill.services.duplicate_review_service.request_slot")
@patch("aiEnrichSkill.services.duplicate_review_service.generate_duplicate_pairs", return_value='{"Camel": "Apache Camel"}')
def test_review_duplicate_skills_merges_aliases_and_marks_verified(_gen, _slot, _batch, _max, _backend):
    repository = MagicMock()
    repository.fetch_pending_duplicate_names.return_value = ["Camel"]
    repository.fetch_all_skill_names.return_value = ["Camel", "Apache Camel"]
    repository.has_pending_enrichment.return_value = False
    repository.merge_skill.return_value = True
    slot = MagicMock()
    slot.__enter__.return_value = True
    _slot.return_value = slot
    scheduler = MagicMock()
    assert review_duplicate_skills(repository, scheduler=scheduler) == 1
    repository.merge_skill.assert_called_once_with("Camel", "Apache Camel")
    repository.mark_skills_verified.assert_called_once_with(["Camel"])
    scheduler.note_success.assert_called_once()


@patch("aiEnrichSkill.services.duplicate_review_service.get_dedup_batch", return_value=10)
def test_review_duplicate_skills_returns_zero_without_pending(_batch):
    repository = MagicMock()
    repository.fetch_pending_duplicate_names.return_value = []
    scheduler = MagicMock()
    assert review_duplicate_skills(repository, scheduler=scheduler) == 0
    repository.fetch_all_skill_names.assert_not_called()
    scheduler.note_stopped.assert_called_once()
