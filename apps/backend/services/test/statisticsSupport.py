"""Helpers for the statistics service tests."""
from unittest.mock import MagicMock


def prepare_jobs_repo(mock_jobs_repo, count: int):
    """Wire the db context manager, the count and the where builder of a jobs repo mock."""
    mock_jobs_repo.get_db.return_value.__enter__.return_value = MagicMock()
    mock_jobs_repo._count_jobs.return_value = count
    mock_jobs_repo.build_where.return_value = (["1=1"], [])
    return mock_jobs_repo
