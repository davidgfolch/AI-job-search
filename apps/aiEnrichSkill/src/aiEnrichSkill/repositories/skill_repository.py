from typing import List, Sequence

from commonlib.repositories.skill_repository import DESCRIPTION_AND_PATH_UPDATE, DESCRIPTION_UPDATE, get_skill_context
from commonlib.skill_category import normalize_categories
from commonlib.skill_learning_path import LearningPathLink, serialize_learning_path
from commonlib.sql.mysqlUtil import MysqlUtil

PENDING_ENRICHMENT_QUERY = "SELECT name FROM job_skills WHERE COALESCE(ai_enriched, 0) = 0{description_filter} LIMIT %s"
EMPTY_DESCRIPTION_FILTER = " AND (description IS NULL OR description = '')"
PENDING_LEARNING_PATH_QUERY = (
    "SELECT name FROM job_skills WHERE ai_enriched = 1 "
    "AND (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) "
    "ORDER BY disabled ASC, name ASC LIMIT %s"
)
UPDATE_LEARNING_PATH_QUERY = (
    "UPDATE job_skills SET learning_path = %s WHERE name = %s "
    "AND (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0)"
)
PENDING_PRIORITY_QUERY = f"SELECT name FROM job_skills WHERE COALESCE(ai_enriched, 0) = 0{EMPTY_DESCRIPTION_FILTER} LIMIT 1"
SKIP_SKILL_QUERY = "UPDATE job_skills SET ai_enriched = 1 WHERE name = %s"
CATEGORIES_QUERY = "SELECT category FROM job_skills WHERE category IS NOT NULL AND category <> '' ORDER BY category"
PENDING_CATEGORY_REVIEW_QUERY = (
    "SELECT name FROM job_skills WHERE ai_enriched = 1 "
    "AND (category IS NULL OR TRIM(category) = '' OR LOWER(category) LIKE '%other%' OR LOWER(category) LIKE '%uncategorized%') "
    "ORDER BY disabled ASC, name ASC LIMIT %s"
)
SKILL_CATEGORY_INPUT_QUERY = "SELECT name, COALESCE(category, ''), COALESCE(description, '') FROM job_skills WHERE name = %s"
UPDATE_CATEGORY_QUERY = "UPDATE job_skills SET category = %s WHERE name = %s"


class SkillRepository:
    """Every `job_skills` read/write performed by aiEnrichSkill.

    Services receive an instance and never touch `MysqlUtil` directly, so the SQL
    (and its guards) lives in one place and the service layer stays DB agnostic.
    """

    def __init__(self, mysql: MysqlUtil):
        self._mysql = mysql

    def fetch_pending_skill_names(self, limit: int, empty_description_only: bool = False) -> List[str]:
        description_filter = EMPTY_DESCRIPTION_FILTER if empty_description_only else ""
        query = PENDING_ENRICHMENT_QUERY.format(description_filter=description_filter)
        return _first_column(self._mysql.fetchAll(query, (limit,)))

    def fetch_pending_learning_path_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_LEARNING_PATH_QUERY, (limit,)))

    def has_pending_enrichment(self) -> bool:
        """Whether tier 1 has work it can actually pick up (the same filter `run_pending_enrichment` uses)."""
        return bool(self._mysql.fetchAll(PENDING_PRIORITY_QUERY))

    def fetch_skill_context(self, name: str) -> str:
        return get_skill_context(self._mysql, name)

    def fetch_pending_category_review_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_CATEGORY_REVIEW_QUERY, (limit,)))

    def fetch_skill_category_input(self, name: str) -> tuple[str, str, str] | None:
        row = self._mysql.fetchOne(SKILL_CATEGORY_INPUT_QUERY, name)
        return (row[0], row[1], row[2]) if row else None

    def save_category(self, name: str, category: str) -> None:
        self._mysql.executeAndCommit(UPDATE_CATEGORY_QUERY, [category, name])

    def fetch_categories(self) -> list[str]:
        """Normalized vocabulary already in use, so the prompt can reuse instead of minting synonyms."""
        names: list[str] = []
        seen: set[str] = set()
        for row in self._mysql.fetchAll(CATEGORIES_QUERY):
            for name in normalize_categories(row[0]):
                if name.lower() not in seen:
                    seen.add(name.lower())
                    names.append(name)
        return names

    def skip_skill(self, name: str) -> None:
        """Mark a skill the model could not describe as done: `ai_enriched = 1` is what takes it out
        of the pending query, so it stops occupying the head of the queue every cycle."""
        self._mysql.executeAndCommit(SKIP_SKILL_QUERY, [name])

    def save_learning_path(self, name: str, learning_path: Sequence[LearningPathLink | str]) -> None:
        self._mysql.executeAndCommit(UPDATE_LEARNING_PATH_QUERY, [serialize_learning_path(learning_path), name])

    def save_skill_result(self, name: str, description: str, category: str, learning_path: Sequence[LearningPathLink | str]) -> None:
        category = ", ".join(normalize_categories(category))
        if learning_path:
            self._mysql.executeAndCommit(DESCRIPTION_AND_PATH_UPDATE, [description, category, serialize_learning_path(learning_path), name])
        else:
            self._mysql.executeAndCommit(DESCRIPTION_UPDATE, [description, category, name])


def _first_column(rows) -> List[str]:
    return [row[0] for row in (rows or [])]
