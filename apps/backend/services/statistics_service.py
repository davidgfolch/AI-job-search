from typing import List, Dict, Any
from repositories.statistics_repository import StatisticsRepository
from repositories.filter_configurations_repository import FilterConfigurationsRepository
from repositories.jobs_repository import JobsRepository
from repositories.skills_repository import SkillsRepository
from services.statistics_archived_service import StatisticsArchivedService
from utils.statistics_records import to_records
from utils.skillDemandUtils import aggregate_skill_demand


class StatisticsService:
    def __init__(
        self,
        repo: StatisticsRepository = None,
        filter_repo: FilterConfigurationsRepository = None,
        jobs_repo: JobsRepository = None,
        skills_repo: SkillsRepository = None,
        archived_service: StatisticsArchivedService = None,
    ):
        self.repo = repo or StatisticsRepository()
        self.filter_repo = filter_repo or FilterConfigurationsRepository()
        self.jobs_repo = jobs_repo or JobsRepository()
        self.skills_repo = skills_repo or SkillsRepository()
        self.archived_service = archived_service or StatisticsArchivedService()

    def get_history_stats(
        self, start_date: str = None, end_date: str = None
    ) -> List[Dict[str, Any]]:
        df = self.repo.get_history_stats_df(start_date=start_date, end_date=end_date)

        # Calculate cumulatives
        if not df.empty:
            df["discarded_cumulative"] = df["discarded"].cumsum()
            df["interview_cumulative"] = df["interview"].cumsum()
        else:
            # Handle empty dataframe to avoid errors or return empty list
            return []

        # Convert to list of dicts for JSON response
        return to_records(df)

    def get_sources_by_date(
        self, start_date: str = None, end_date: str = None
    ) -> List[Dict[str, Any]]:
        df = self.repo.get_sources_by_date_df(start_date=start_date, end_date=end_date)
        return to_records(df)

    def get_sources_by_hour(
        self, start_date: str = None, end_date: str = None
    ) -> List[Dict[str, Any]]:
        df = self.repo.get_sources_by_hour_df(start_date=start_date, end_date=end_date)
        return to_records(df)

    def get_sources_by_weekday(
        self, start_date: str = None, end_date: str = None
    ) -> list[dict]:
        df = self.repo.get_sources_by_weekday_df(
            start_date=start_date, end_date=end_date
        )
        return to_records(df)

    def get_filter_configuration_stats(
        self, start_date: str = None, end_date: str = None
    ) -> List[Dict[str, Any]]:
        configs = self.filter_repo.find_all()
        results = []
        with self.jobs_repo.get_db() as db:
            for config in configs:
                # Only include if statistics flag is True (default to True for backward compatibility)
                if not config.get("statistics", True):
                    continue

                filters = config.get("filters", {})
                # The chart range is the only date window: with no range ("All") the count must cover
                # every job, and a selected range replaces the config's own day window. Applying the
                # config's days_old would intersect that window and show fewer jobs than the range.
                where_clauses, params = self.jobs_repo.build_where(
                    search=filters.get("search"),
                    status=None,
                    not_status=None,
                    days_old=None,
                    salary=filters.get("salary"),
                    sql_filter=filters.get("sql_filter"),
                    boolean_filters=None,
                    ids=filters.get("ids"),
                    created_after=None,
                    start_date=start_date,
                    end_date=end_date,
                )
                where_str = " AND ".join(where_clauses)
                count = self.jobs_repo._count_jobs(db, where_str, params)
                results.append({"name": config["name"], "count": count})
        return results

    def get_skill_demand_stats(self, start_date: str = None, end_date: str = None, include_old_jobs: bool = True,
                               mode: str = "required", category: str = "All", limit: int = 50) -> Dict[str, Any]:
        rows = [{"_src": "job", **r} for r in self.repo.get_skill_demand_rows(start_date=start_date, end_date=end_date)]
        if include_old_jobs:
            rows += [{"_src": "snap", **r} for r in self.archived_service.get_skill_demand_rows(start_date=start_date, end_date=end_date)]
        skills = self.skills_repo.list_skills()["items"]
        skill_catalog = [{"name": s.name, "category": s.category} for s in skills]
        return aggregate_skill_demand(rows, skill_catalog, mode=mode, category=category, limit=limit)
