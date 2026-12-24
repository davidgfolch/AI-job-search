from unittest.mock import MagicMock

import pandas as pd

from repositories.jobs_repository import JobsRepository
from services.statistics_service import StatisticsService
from services.test.statisticsSupport import prepare_jobs_repo


def test_get_history_stats(service, mock_repo):
    # Mock data
    data = {"dateCreated": ["2023-01-01", "2023-01-02"], "applied": [1, 2], "discarded": [3, 4], "interview": [0, 1]}
    mock_repo.get_history_stats_df.return_value = pd.DataFrame(data)
    result = service.get_history_stats()
    mock_repo.get_history_stats_df.assert_called_once()
    assert len(result) == 2
    assert result[0]["discarded_cumulative"] == 3
    assert result[1]["discarded_cumulative"] == 7  # 3 + 4
    assert result[0]["interview_cumulative"] == 0
    assert result[1]["interview_cumulative"] == 1  # 0 + 1


def test_get_sources_by_date(service, mock_repo):
    mock_repo.get_sources_by_date_df.return_value = pd.DataFrame({"dateCreated": [], "total": [], "source": []})
    service.get_sources_by_date()
    mock_repo.get_sources_by_date_df.assert_called_once()


def test_get_sources_by_hour(service, mock_repo):
    mock_repo.get_sources_by_hour_df.return_value = pd.DataFrame({"hour": [], "source": [], "total": []})
    service.get_sources_by_hour()
    mock_repo.get_sources_by_hour_df.assert_called_once()


def test_get_filter_configuration_stats_removes_boolean_filters(service, mock_filter_repo, mock_jobs_repo):
    config = {"name": "Test Config", "statistics": True, "filters": {"search": "python", "status": "applied", "not_status": "discarded", "days_old": 7, "ignored": True, "applied": True}}
    mock_filter_repo.find_all.return_value = [config]
    prepare_jobs_repo(mock_jobs_repo, count=10)
    result = service.get_filter_configuration_stats()
    assert len(result) == 1
    assert result[0]["count"] == 10
    # CRITICAL ASSERTION: Check that build_where was called with None for status, not_status and boolean_filters
    mock_jobs_repo.build_where.assert_called_once()
    call_kwargs = mock_jobs_repo.build_where.call_args[1]
    assert call_kwargs.get("status") is None
    assert call_kwargs.get("not_status") is None
    assert call_kwargs.get("boolean_filters") is None
    assert call_kwargs.get("search") == "python"
    assert call_kwargs.get("days_old") is None


def test_get_history_stats_with_dates(service, mock_repo):
    df = pd.DataFrame({"dateCreated": ["2023-01-01"], "applied": [1], "discarded": [0], "interview": [0]})
    mock_repo.get_history_stats_df.return_value = df
    service.get_history_stats(start_date="2023-01-01", end_date="2023-12-31")
    mock_repo.get_history_stats_df.assert_called_once_with(start_date="2023-01-01", end_date="2023-12-31")


def test_get_filter_configuration_stats_with_dates(service, mock_filter_repo, mock_jobs_repo):
    mock_filter_repo.find_all.return_value = [{"name": "Test", "statistics": True, "filters": {}}]
    prepare_jobs_repo(mock_jobs_repo, count=5)
    service.get_filter_configuration_stats(start_date="2023-01-01", end_date="2023-12-31")
    call_kwargs = mock_jobs_repo.build_where.call_args[1]
    assert call_kwargs.get("start_date") == "2023-01-01"
    assert call_kwargs.get("end_date") == "2023-12-31"


def test_get_filter_configuration_stats_skips_configs_with_statistics_off(service, mock_filter_repo, mock_jobs_repo):
    mock_filter_repo.find_all.return_value = [{"name": "Shown", "statistics": True, "filters": {}}, {"name": "Hidden", "statistics": False, "filters": {}}]
    prepare_jobs_repo(mock_jobs_repo, count=3)
    assert service.get_filter_configuration_stats() == [{"name": "Shown", "count": 3}]


def test_get_filter_configuration_stats_builds_the_count_query_from_the_config_filters(mock_filter_repo):
    # The count must come from the configuration filters, so the real builder is used here.
    mock_filter_repo.find_all.return_value = [{"name": "JVM Spring", "statistics": True, "filters": {"search": "jvm", "salary": "30", "sql_filter": "title LIKE '%java%'", "ids": [4, 5]}}]
    jobs_repo = JobsRepository()
    jobs_repo.get_db = MagicMock()
    jobs_repo.get_db.return_value.__enter__.return_value = MagicMock()
    jobs_repo._count_jobs = MagicMock(return_value=987)
    service = StatisticsService(repo=MagicMock(), filter_repo=mock_filter_repo, jobs_repo=jobs_repo)
    result = service.get_filter_configuration_stats(start_date="2026-09-14", end_date="2026-12-14")
    assert result == [{"name": "JVM Spring", "count": 987}]
    where, params = jobs_repo._count_jobs.call_args[0][1:]
    assert "title LIKE %s" in where
    assert "(title LIKE '%java%')" in where
    assert "salary RLIKE %s" in where
    assert "id IN (%s, %s)" in where
    assert "created >= %s" in where
    assert "created < DATE_ADD(DATE(%s), INTERVAL 1 DAY)" in where
    assert params == ["%jvm%", "%jvm%", "30", "30", 4, 5, "2026-09-14", "2026-12-14"]


def test_get_filter_configuration_stats_without_range_drops_config_days_old(service, mock_filter_repo, mock_jobs_repo):
    # With the "All" range there is no date window, so the config's days_old must not hide old jobs.
    mock_filter_repo.find_all.return_value = [{"name": "Test", "statistics": True, "filters": {"days_old": 1}}]
    prepare_jobs_repo(mock_jobs_repo, count=5)
    service.get_filter_configuration_stats()
    call_kwargs = mock_jobs_repo.build_where.call_args[1]
    assert call_kwargs.get("days_old") is None
    assert call_kwargs.get("start_date") is None
    assert call_kwargs.get("end_date") is None


def test_get_sources_by_weekday_returns_json_safe_records_for_null_source(service, mock_repo):
    # A NULL web_page becomes NaN in pandas and breaks JSON serialization; it must come back as None.
    mock_repo.get_sources_by_weekday_df.return_value = pd.DataFrame({"weekday": [1, 2], "source": [float("nan"), "Linkedin"], "total": [4.0, 7.0]})
    result = service.get_sources_by_weekday()
    assert result[0]["source"] is None
    assert result[0]["total"] == 4.0
    assert result[1]["source"] == "Linkedin"


def test_get_filter_configuration_stats_with_range_drops_config_days_old(service, mock_filter_repo, mock_jobs_repo):
    # A chart range replaces the config's own day window, so both filters do not intersect.
    mock_filter_repo.find_all.return_value = [{"name": "Test", "statistics": True, "filters": {"days_old": 1}}]
    prepare_jobs_repo(mock_jobs_repo, count=5)
    service.get_filter_configuration_stats(start_date="2023-10-01", end_date="2023-12-31")
    call_kwargs = mock_jobs_repo.build_where.call_args[1]
    assert call_kwargs.get("days_old") is None
    assert call_kwargs.get("start_date") == "2023-10-01"
    assert call_kwargs.get("end_date") == "2023-12-31"


def _skills_service(rows, archived=None, catalog=None):
    repo = MagicMock()
    repo.get_skill_demand_rows.return_value = rows
    archived_svc = MagicMock()
    archived_svc.get_skill_demand_rows.return_value = archived or []
    skills_repo = MagicMock()
    skills_repo.list_skills.return_value = {'items': [type('S', (), s)() for s in (catalog or [])]}
    return StatisticsService(repo=repo, filter_repo=MagicMock(), jobs_repo=MagicMock(), skills_repo=skills_repo, archived_service=archived_svc), repo, archived_svc


def test_get_skill_demand_stats_aggregates_required_and_category():
    svc, _, _ = _skills_service(
        rows=[{'id': 1, 'required_technologies': 'Python, SQL', 'optional_technologies': 'Docker'},
              {'id': 2, 'required_technologies': 'python, React', 'optional_technologies': ''},
              {'id': 3, 'required_technologies': 'SQL', 'optional_technologies': 'Python'}],
        catalog=[{'name': 'Python', 'category': 'Backend'}, {'name': 'SQL', 'category': 'Data'}, {'name': 'React', 'category': 'Frontend'}, {'name': 'Docker', 'category': 'DevOps'}])
    result = svc.get_skill_demand_stats(include_old_jobs=False, mode='required', category='All', limit=50)
    assert result['items'][0] == {'name': 'Python', 'count': 2, 'category': 'Backend'}
    assert {i['name'] for i in result['items']} == {'Python', 'SQL', 'React'}
    assert 'All' in result['categories'] and 'Backend' in result['categories']


def test_get_skill_demand_stats_mode_optional_and_all_and_limit():
    rows = [{'id': 1, 'required_technologies': 'Python', 'optional_technologies': 'Docker'},
            {'id': 2, 'required_technologies': 'SQL', 'optional_technologies': 'Python'}]
    svc, _, _ = _skills_service(rows=rows, catalog=[{'name': 'Python', 'category': 'Backend'}, {'name': 'SQL', 'category': 'Data'}, {'name': 'Docker', 'category': 'DevOps'}])
    optional = svc.get_skill_demand_stats(include_old_jobs=False, mode='optional', category='All', limit=50)
    assert {i['name'] for i in optional['items']} == {'Docker', 'Python'}
    both = svc.get_skill_demand_stats(include_old_jobs=False, mode='all', category='All', limit=1)
    assert len(both['items']) == 1 and both['items'][0]['name'] == 'Python' and both['items'][0]['count'] == 2


def test_get_skill_demand_stats_category_filter_and_include_old_jobs():
    svc, repo, archived = _skills_service(
        rows=[{'id': 1, 'required_technologies': 'Python', 'optional_technologies': ''}],
        archived=[{'id': 2, 'required_technologies': 'Python, React', 'optional_technologies': ''}],
        catalog=[{'name': 'Python', 'category': 'Backend'}, {'name': 'React', 'category': 'Frontend'}])
    result = svc.get_skill_demand_stats(include_old_jobs=True, mode='required', category='Frontend', limit=50)
    assert result['items'] == [{'name': 'React', 'count': 1, 'category': 'Frontend'}]
    archived.get_skill_demand_rows.assert_called_once()
    repo.get_skill_demand_rows.assert_called_once()


def test_get_skill_demand_stats_excludes_old_jobs_when_flag_false():
    svc, _, archived = _skills_service(rows=[{'id': 1, 'required_technologies': 'Python', 'optional_technologies': ''}],
                                       archived=[{'id': 2, 'required_technologies': 'Python', 'optional_technologies': ''}],
                                       catalog=[{'name': 'Python', 'category': 'Backend'}])
    result = svc.get_skill_demand_stats(include_old_jobs=False, mode='required', category='All', limit=50)
    assert result['items'][0]['count'] == 1
    archived.get_skill_demand_rows.assert_not_called()
