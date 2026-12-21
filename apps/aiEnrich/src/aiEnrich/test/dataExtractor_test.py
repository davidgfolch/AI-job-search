import pytest
from unittest.mock import MagicMock, patch

from ..dataExtractor import _save, _process_job_safe

from .dataExtractor_mocks import (
    ENRICHMENT_JSON, enrich_repo, ollama_response, process_job_patches,
)


class TestSave:
    def test_save(self):
        repo = MagicMock()
        with patch('aiEnrich.dataExtractor._notify_watcher_backend') as notify:
            _save(repo, 1, {'salary': '100k', 'required_technologies': ['Java', 'Python'], 'optional_technologies': ['Docker'], 'modality': ['REMOTE'], 'hybrid_info': '2 days office'})
        repo.update_enrichment.assert_called_once_with(1, '100k', 'Java, Python', 'Docker', ['REMOTE'], '2 days office')
        repo.register_inferred_skills.assert_called_once_with(['Java', 'Python', 'Docker'])
        notify.assert_called_once_with([1])

    def test_save_splits_and_cleans_garbage_skills(self):
        repo = MagicMock()
        with patch('aiEnrich.dataExtractor._notify_watcher_backend'):
            _save(repo, 1, {'salary': None, 'required_technologies': ['Java/Spring', 'etc.', 'Version 8 or later'], 'optional_technologies': ['java and docker', 'N/A'], 'modality': None, 'hybrid_info': None})
        repo.update_enrichment.assert_called_once_with(1, None, 'Java, Spring', 'java, docker', None, None)
        repo.register_inferred_skills.assert_called_once_with(['Java', 'Spring', 'java', 'docker'])


class TestProcessJobSafeBackend:
    def test_uses_openrouter_when_backend_openrouter(self):
        repo = enrich_repo()
        with process_job_patches(backend="openrouter") as deps:
            deps.openrouter.return_value = ENRICHMENT_JSON
            _process_job_safe(repo, 1, 1, 0, "enrich")
        deps.openrouter.assert_called_once()
        deps.ollama.assert_not_called()
        deps.save.assert_called_once()

    def test_uses_ollama_when_backend_ollama(self):
        repo = enrich_repo()
        with process_job_patches() as deps:
            deps.ollama.return_value = ollama_response()
            _process_job_safe(repo, 1, 1, 0, "enrich")
        deps.ollama.assert_called_once()
        assert deps.ollama.call_args.kwargs["return_metadata"] is True
        assert deps.ollama.call_args.kwargs["response_schema"]["required"] == ["required_technologies", "optional_technologies", "salary", "modality", "hybrid_info"]
        deps.openrouter.assert_not_called()
        deps.save.assert_called_once()

    @pytest.mark.parametrize("llm_modality, markdown, expected_modality", [
        (["HYBRID"], "Oferta 100% remoto.", ["REMOTE"]),              # the offer's own cue wins over a hallucinated arrangement
        (["REMOTE"], "Modelo híbrido.", ["HYBRID"]),                  # deterministic value replaces the stale model one
        ([], "Remoto o híbrido.", ["REMOTE", "HYBRID"]),              # no model value: deterministic fills it in canonical order
        (["ON_SITE"], "Backend in Java.", None),                      # no cue in the offer: a model guess is dropped
        (None, "Backend in Java.", None),                             # nothing found anywhere -> COALESCE keeps the scrape-time value
        (["INVALID"], "Backend in Java.", None),                     # invalid value dropped, nothing to replace it
    ])
    def test_deterministic_modality_wins_over_the_model(self, llm_modality, markdown, expected_modality):
        """extract_modalities overrides a valid model answer; the model only fills a gap the offer does not state.
        An empty deterministic result leaves the model value untouched (None/invalid keeps the scrape-time value via COALESCE)."""
        repo = enrich_repo()
        payload = {"required_technologies": [], "optional_technologies": [], "salary": "100k", "modality": llm_modality, "hybrid_info": None}
        with process_job_patches(fake_save=False, fake_parse=True) as deps, \
             patch("aiEnrich.dataExtractor.mapJob", return_value=("Job", "Comp", markdown)):
            deps.query_and_parse.return_value = (payload, MagicMock())
            _process_job_safe(repo, 1, 1, 0, "enrich")
        repo.update_enrichment.assert_called_once()
        assert repo.update_enrichment.call_args.args[4] == expected_modality

    def test_location_column_feeds_the_deterministic_reading(self):
        """The repository now selects `location`, so a cue stated only there still wins over the model."""
        repo = enrich_repo()
        repo.get_job_to_enrich.return_value = (1, "Job", "Desc", "Comp", None, "Remote")
        payload = {"required_technologies": [], "optional_technologies": [], "salary": None, "modality": ["ON_SITE"], "hybrid_info": None}
        with process_job_patches(fake_save=False, fake_parse=True) as deps:
            deps.query_and_parse.return_value = (payload, MagicMock())
            _process_job_safe(repo, 1, 1, 0, "enrich")
        repo.update_enrichment.assert_called_once()
        assert repo.update_enrichment.call_args.args[4] == ["REMOTE"]

    def test_ungrounded_technologies_never_reach_update_enrichment(self):
        repo = enrich_repo()
        payload = {"required_technologies": ["Java"], "optional_technologies": ["Docker", "Kubernetes"], "salary": None, "modality": ["REMOTE"], "hybrid_info": None}
        with process_job_patches(fake_save=False, fake_parse=True) as deps, \
             patch("aiEnrich.dataExtractor.mapJob", return_value=("Job", "Comp", "Oferta remota con Java y Spring Boot")):
            deps.query_and_parse.return_value = (payload, MagicMock())
            _process_job_safe(repo, 1, 1, 0, "enrich")
        repo.update_enrichment.assert_called_once()
        assert repo.update_enrichment.call_args.args[1:] == (None, "Java", None, ["REMOTE"], None)

    def test_hallucinated_hybrid_info_never_reaches_update_enrichment(self):
        repo = enrich_repo()
        payload = {"required_technologies": ["Java"], "optional_technologies": [], "salary": None, "modality": ["REMOTE"],
                   "hybrid_info": "Hybrid work, with 2 days per week in the office and 5 days per week remote, with a flexible schedule."}
        with process_job_patches(fake_save=False, fake_parse=True) as deps, \
             patch("aiEnrich.dataExtractor.mapJob", return_value=("Job", "Comp", "Remote, Full-time. Backend in Java.")):
            deps.query_and_parse.return_value = (payload, MagicMock())
            _process_job_safe(repo, 1, 1, 0, "enrich")
        repo.update_enrichment.assert_called_once()
        assert repo.update_enrichment.call_args.args[4:] == (["REMOTE"], None)

    def test_salary_in_title_is_recovered_when_model_returns_null(self):
        repo = enrich_repo()
        payload = {"required_technologies": ["React"], "optional_technologies": [], "salary": None, "modality": ["HYBRID"], "hybrid_info": None}
        with process_job_patches(fake_save=False, fake_parse=True) as deps, \
             patch("aiEnrich.dataExtractor.mapJob", return_value=("Full Stack Engineer | €40K - €60K", "Comp", "Remote, Full-time. Backend in Java.")):
            deps.query_and_parse.return_value = (payload, MagicMock())
            _process_job_safe(repo, 1, 1, 0, "enrich")
        repo.update_enrichment.assert_called_once()
        assert "40K" in repo.update_enrichment.call_args.args[1]
