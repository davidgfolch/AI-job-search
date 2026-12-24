import pytest

from commonlib.company.company_normalizer import UNSPECIFIED_COMPANY
from commonlib.ai.ai_helpers import RETRY_ERROR_PREFIX, TOO_LONG_CONTEXT_REASON
from commonlib.repositories.test.aiEnrichRepository_fixtures import mockRepo


@pytest.mark.parametrize("call", [
    lambda repo: repo.count_pending_enrichment(),
    lambda repo: repo.get_job_to_enrich(1),
    lambda repo: list(repo.iter_pending_enrichment_batches()),
])
def test_pending_queries_treat_null_flags_as_unset(call):
    mock_mysql, repo = mockRepo()
    call(repo)
    assert "COALESCE(ignored,0)" in mock_mysql.last_query


def test_count_pending_enrichment():
    mock_mysql, repo = mockRepo()
    mock_mysql.count_result = 5
    assert repo.count_pending_enrichment() == 5
    assert "ai_enrich_error" in mock_mysql.last_query
def test_iter_pending_enrichment_batches_no_configs():
    mock_mysql, repo = mockRepo()
    mock_mysql.fallback_batches = [[(1,), (2,)]]
    assert list(repo.iter_pending_enrichment_batches()) == [[1, 2]]
    assert "ai_enrich_error" in mock_mysql.last_query
def test_iter_pending_enrichment_batches_configs_first_then_rest():
    mock_mysql, repo = mockRepo()
    mock_mysql.configs_result = [(1, "Python", '{"search": "python"}')]
    mock_mysql.match_batches = [[(5,), (1,)]]
    mock_mysql.fallback_batches = [[(2,), (3,)]]
    assert list(repo.iter_pending_enrichment_batches()) == [[5, 1], [2, 3]]

def test_iter_pending_enrichment_batches_uses_default_batch_size():
    mock_mysql, repo = mockRepo()
    mock_mysql.fallback_batches = [[(1,)]]
    list(repo.iter_pending_enrichment_batches())
    _, params = next((q, p) for q, p in mock_mysql.fetch_all_calls if "created desc LIMIT %s" in q)
    assert params == (10,)


def test_iter_pending_enrichment_batches_priority_excludes_ai_enriched_filter():
    mock_mysql, repo = mockRepo()
    mock_mysql.configs_result = [(1, "Backend", '{"ai_enriched": true, "applied": true}')]
    list(repo.iter_pending_enrichment_batches())
    match_query = next(q for q, _ in mock_mysql.fetch_all_calls if "created DESC, id DESC" in q)
    assert "`ai_enriched` =" not in match_query
    assert "`applied` = 1" in match_query

def test_config_for_job_exposes_priority_config():
    mock_mysql, repo = mockRepo()
    mock_mysql.configs_result = [(1, "Python", '{}')]
    mock_mysql.match_batches = [[(5,)]]
    mock_mysql.fallback_batches = [[(2,)]]
    assert list(repo.iter_pending_enrichment_batches()) == [[5], [2]]
    assert repo.config_for_job(5) == "Python"
    assert repo.config_for_job(2) is None

def test_get_job_to_enrich():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_one_result = (1, "Title", "Markdown", "Company", "18.000€/año", "Remote")
    assert repo.get_job_to_enrich(1) == (1, "Title", "Markdown", "Company", "18.000€/año", "Remote")
    assert "salary" in mock_mysql.last_query
    assert "location" in mock_mysql.last_query

def test_get_enrichment_error_id_retry():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = [(10,)]
    assert repo.get_enrichment_error_id_retry() == 10

    mock_mysql.fetch_all_result = []
    assert repo.get_enrichment_error_id_retry() is None

def test_get_job_to_retry():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_one_result = (1, "Title", "MD", "Co", None, "Híbrido")
    assert repo.get_job_to_retry(1) == (1, "Title", "MD", "Co", None, "Híbrido")
    assert "salary" in mock_mysql.last_query
    assert "location" in mock_mysql.last_query

def test_update_enrichment():
    mock_mysql, repo = mockRepo()
    repo.update_enrichment(1, "100k", "python", "java", ["REMOTE"], "2 days office")
    assert mock_mysql.update_called
    assert "salary=%s" in mock_mysql.last_query
    assert "hybrid_info=%s" in mock_mysql.last_query
    assert "required_technologies=COALESCE(%s, required_technologies)" in mock_mysql.last_query
    assert "modality=%s" in mock_mysql.last_query
    assert "COALESCE(%s, modality)" not in mock_mysql.last_query
    assert mock_mysql.last_params[3] == "REMOTE"
    assert mock_mysql.last_params[4] == "2 days office"

def test_update_enrichment_clears_rejected_salary_and_hybrid_info():
    mock_mysql, repo = mockRepo()
    repo.update_enrichment(1, None, None, None, None, None)
    assert mock_mysql.last_params == (None, None, None, None, None, 1)

def test_update_enrichment_error():
    mock_mysql, repo = mockRepo()
    repo.update_enrichment_error(1, "Error message", is_enrichment=True)
    assert "ai_enrich_error" in mock_mysql.last_query
    assert mock_mysql.last_params["ai_enriched"] is False

    repo.update_enrichment_error(1, "Error", is_enrichment=False)
    assert "cv_match_percentage" in mock_mysql.last_query

def test_update_unspecified_company():
    mock_mysql, repo = mockRepo()
    repo.update_unspecified_company(1, "Tech Corp")
    assert mock_mysql.update_called
    assert "TRIM(company)=''" in mock_mysql.last_query
    assert f"'{UNSPECIFIED_COMPANY}'" in mock_mysql.last_query
    assert mock_mysql.last_params == ("Tech Corp", 1)

def test_update_unspecified_company_truncates():
    mock_mysql, repo = mockRepo()
    repo.update_unspecified_company(1, "x" * 300)
    assert len(mock_mysql.last_params[0]) == 200
    assert mock_mysql.last_params[0].endswith("[...]")

def test_update_unspecified_company_ignores_blank():
    mock_mysql, repo = mockRepo()
    repo.update_unspecified_company(1, "   ")
    assert mock_mysql.last_params == (None, 1)

def test_refresh_duplicated_of():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = [(42,)]
    repo.refresh_duplicated_of(1, "Title", "Tech Corp")
    assert mock_mysql.updates[-1][1] == (42, 1)
    assert "duplicated_id IS NULL" in mock_mysql.updates[-1][0]

def test_refresh_duplicated_of_excludes_itself():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = [(42,)]
    repo.refresh_duplicated_of(7, "Title", "Tech Corp")
    query, params = mock_mysql.fetch_all_calls[0]
    assert "id != %s" in query
    assert params == ["Title", "Tech Corp", 7]

def test_refresh_duplicated_of_no_match():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = []
    repo.refresh_duplicated_of(1, "Title", "Tech Corp")
    assert mock_mysql.update_called is False

def test_refresh_duplicated_of_unspecified_company():
    mock_mysql, repo = mockRepo()
    assert repo.refresh_duplicated_of(1, "Title", UNSPECIFIED_COMPANY) is None
    assert mock_mysql.fetch_all_calls == []
    assert mock_mysql.updates == []

def test_count_pending_cv_match():
    mock_mysql, repo = mockRepo()
    mock_mysql.count_result = 3
    assert repo.count_pending_cv_match() == 3
def test_register_inferred_skills_inserts_unverified_without_duplicates():
    mock_mysql, repo = mockRepo()
    assert repo.register_inferred_skills(["Camel", "camel", "Apache Camel", "", "one two three four"]) == 2
    assert "INSERT IGNORE INTO job_skills" in mock_mysql.last_query and "verified" in mock_mysql.last_query
    assert mock_mysql.last_params == ("Apache Camel",)
def test_get_pending_cv_match_ids():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = [(10,), (20,)]
    assert repo.get_pending_cv_match_ids(5) == [10, 20]
def test_get_job_to_match_cv():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_one_result = (1, "T", "M", "C")
    assert repo.get_job_to_match_cv(1) == (1, "T", "M", "C")
def test_update_cv_match():
    mock_mysql, repo = mockRepo()
    repo.update_cv_match(1, 95)
    assert mock_mysql.update_called
    assert "cv_match_percentage" in mock_mysql.last_query
def test_skip_enrichment_marks_enriched_so_it_leaves_the_queue():
    mock_mysql, repo = mockRepo()
    assert repo.skip_enrichment(7) == 1
    assert mock_mysql.last_query.startswith("UPDATE jobs SET")
    assert "ai_enriched" in mock_mysql.last_query
    assert mock_mysql.last_params == {'ai_enriched': True, 'ai_enrich_error': TOO_LONG_CONTEXT_REASON}
def test_skip_enrichment_truncates_custom_reason():
    mock_mysql, repo = mockRepo()
    repo.skip_enrichment(7, "x" * 600)
    assert len(mock_mysql.last_params['ai_enrich_error']) == 500

def test_get_enrichment_error_id_retry_excludes_too_long_context():
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = []
    repo.get_enrichment_error_id_retry()
    assert f"ai_enrich_error != '{TOO_LONG_CONTEXT_REASON}'" in mock_mysql.last_query

def test_get_enrichment_error_id_retry_excludes_already_retried_errors():
    """The retry pass must not hand the same job back forever: an error it already retried is skipped."""
    mock_mysql, repo = mockRepo()
    mock_mysql.fetch_all_result = []
    repo.get_enrichment_error_id_retry()
    assert f"ai_enrich_error NOT LIKE '{RETRY_ERROR_PREFIX}%'" in mock_mysql.last_query
