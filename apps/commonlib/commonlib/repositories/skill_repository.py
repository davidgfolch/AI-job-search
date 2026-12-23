from typing import List, Sequence
from commonlib.skill.skill_context import build_skill_context
from commonlib.skill.skill_learning_path import LearningPathLink, serialize_learning_path
from commonlib.sql.mysqlUtil import MysqlUtil

DESCRIPTION_UPDATE = "UPDATE job_skills SET description = %s, category = %s, ai_enriched = 1, enrich_requested = 0, enrich_error = NULL WHERE LOWER(name) = LOWER(%s)"
DESCRIPTION_AND_PATH_UPDATE = (
    "UPDATE job_skills SET description = %s, category = %s, ai_enriched = 1, enrich_requested = 0, enrich_error = NULL, "
    "learning_path = CASE WHEN (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) "
    "THEN %s ELSE learning_path END WHERE LOWER(name) = LOWER(%s)"
)
SKILL_CONTEXT_QUERY = (
    "SELECT required_technologies, optional_technologies, title, markdown "
    "FROM jobs WHERE required_technologies LIKE %s OR optional_technologies LIKE %s LIMIT 20"
)


def get_skill_context(mysql: MysqlUtil, skill_name: str) -> str:
    """Repository query for job context; parsing stays in `commonlib.skill.skill_context`."""
    search_term = f"%{skill_name}%"
    rows = mysql.fetchAll(SKILL_CONTEXT_QUERY, (search_term, search_term))
    return build_skill_context(rows, skill_name)


class SkillRepository:
    """Every `job_skills` read/write used by the shared skill-enrichment loop."""

    def __init__(self, mysql: MysqlUtil):
        self._mysql = mysql

    def fetch_pending_skill_names(self, limit: int, check_empty_description_only: bool = True) -> List[str]:
        auto_pending = "((ai_enriched = 0 OR ai_enriched IS NULL) AND verified = 1 AND (enrich_error IS NULL OR enrich_error = '')"
        if check_empty_description_only:
            auto_pending += " AND (description IS NULL OR description = '')"
        where_clause = f"{auto_pending}) OR enrich_requested = 1"
        rows = self._mysql.fetchAll(f"SELECT name FROM job_skills WHERE {where_clause} ORDER BY enrich_requested DESC, modified DESC, name ASC LIMIT {limit}")
        return [row[0] for row in (rows or [])]

    def has_requested_enrichment(self) -> bool:
        rows = self._mysql.fetchAll("SELECT name FROM job_skills WHERE enrich_requested = 1 LIMIT 1")
        return bool(rows)

    def fetch_skill_context(self, name: str) -> str:
        return get_skill_context(self._mysql, name)

    def save_skill_result(self, name: str, description: str, category: str, learning_path: Sequence[LearningPathLink | str]) -> None:
        if learning_path:
            self._mysql.executeAndCommit(DESCRIPTION_AND_PATH_UPDATE, [description, category, serialize_learning_path(learning_path), name])
        else:
            self._mysql.executeAndCommit(DESCRIPTION_UPDATE, [description, category, name])
