from typing import List, Sequence

from commonlib.repositories.skill_repository import DESCRIPTION_AND_PATH_UPDATE, DESCRIPTION_UPDATE, get_skill_context
from commonlib.skill_category import normalize_categories
from commonlib.skill_learning_path import LearningPathLink, serialize_learning_path
from commonlib.skill_names import replace_skill_token, split_skill_names
from commonlib.sql.mysqlUtil import MysqlUtil

PENDING_ENRICHMENT_QUERY = (
    "SELECT name FROM job_skills WHERE (((ai_enriched = 0 OR ai_enriched IS NULL) AND (verified = 0 OR verified IS NULL){description_filter}) "
    "OR enrich_requested = 1) LIMIT %s"
)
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
PENDING_PRIORITY_QUERY = (
    "SELECT name FROM job_skills WHERE (((ai_enriched = 0 OR ai_enriched IS NULL) AND (verified = 0 OR verified IS NULL)"
    f"{EMPTY_DESCRIPTION_FILTER}) OR enrich_requested = 1) LIMIT 1"
)
SKIP_SKILL_QUERY = "UPDATE job_skills SET ai_enriched = 1, enrich_requested = 0 WHERE name = %s"
CATEGORIES_QUERY = "SELECT category FROM job_skills WHERE category IS NOT NULL AND category <> '' ORDER BY category"
PENDING_CATEGORY_REVIEW_QUERY = (
    "SELECT name FROM job_skills WHERE ai_enriched = 1 "
    "AND (category IS NULL OR TRIM(category) = '' OR LOWER(category) LIKE '%other%' OR LOWER(category) LIKE '%uncategorized%') "
    "ORDER BY disabled ASC, name ASC LIMIT %s"
)
SKILL_CATEGORY_INPUT_QUERY = "SELECT name, COALESCE(category, ''), COALESCE(description, '') FROM job_skills WHERE name = %s"
UPDATE_CATEGORY_QUERY = "UPDATE job_skills SET category = %s WHERE name = %s"
PENDING_DUPLICATE_NAMES_QUERY = "SELECT name FROM job_skills WHERE verified = 0 ORDER BY name LIMIT %s"
ALL_SKILL_NAMES_QUERY = "SELECT name FROM job_skills ORDER BY name LIMIT %s"
MARK_SKILLS_VERIFIED_QUERY = "UPDATE job_skills SET verified = 1 WHERE name = %s"
SKILL_ROW_QUERY = "SELECT name, description, category, learning_path, ai_enriched, verified, enrich_requested FROM job_skills WHERE name = %s"
MERGE_SKILL_QUERY = (
    "UPDATE job_skills SET "
    "description = COALESCE(NULLIF(description, ''), %s), "
    "category = COALESCE(NULLIF(category, ''), %s), "
    "learning_path = CASE WHEN (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) THEN %s ELSE learning_path END, "
    "ai_enriched = GREATEST(COALESCE(ai_enriched, 0), COALESCE(%s, 0)), "
    "verified = GREATEST(COALESCE(verified, 0), COALESCE(%s, 0)), "
    "enrich_requested = GREATEST(COALESCE(enrich_requested, 0), COALESCE(%s, 0)) WHERE name = %s"
)
DELETE_SKILL_QUERY = "DELETE FROM job_skills WHERE name = %s"
INSERT_INFERRED_SKILL_QUERY = "INSERT IGNORE INTO job_skills (name, ai_enriched, verified) VALUES (%s, 0, 0)"
ENRICHED_JOB_BY_KEYWORD_QUERY = (
    "SELECT required_technologies, optional_technologies FROM jobs "
    "WHERE ai_enriched = 1 AND (required_technologies IS NOT NULL OR optional_technologies IS NOT NULL) "
    "AND (title LIKE %s OR markdown LIKE %s) ORDER BY created DESC LIMIT %s"
)
RECENT_ENRICHED_JOBS_QUERY = (
    "SELECT required_technologies, optional_technologies FROM jobs "
    "WHERE ai_enriched = 1 AND (required_technologies IS NOT NULL OR optional_technologies IS NOT NULL) "
    "ORDER BY created DESC LIMIT %s"
)
SKILL_TABLES = ("jobs", "job_snapshots")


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

    def fetch_pending_duplicate_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_DUPLICATE_NAMES_QUERY, (limit,)))

    def fetch_all_skill_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(ALL_SKILL_NAMES_QUERY, (limit,)))

    def mark_skills_verified(self, names: Sequence[str]) -> None:
        for name in names:
            self._mysql.executeAndCommit(MARK_SKILLS_VERIFIED_QUERY, [name])

    def merge_skill(self, alias: str, canonical: str) -> bool:
        """Merge `alias` into `canonical`, delete the alias row and rename job tokens."""
        alias_row = self._mysql.fetchOne(SKILL_ROW_QUERY, alias)
        canonical_row = self._mysql.fetchOne(SKILL_ROW_QUERY, canonical)
        if not alias_row or not canonical_row or alias == canonical:
            return False
        self._mysql.executeAndCommit(MERGE_SKILL_QUERY, [
            alias_row[1], alias_row[2], alias_row[3], alias_row[4], alias_row[5], alias_row[6], canonical_row[0]
        ])
        self._mysql.executeAndCommit(DELETE_SKILL_QUERY, [alias])
        self._replace_skill_in_jobs(alias, canonical)
        return True

    def learn_skills_from_keywords(self, keywords: Sequence[str], limit: int = 200) -> int:
        """Learn new skills from enriched jobs found by the business search keywords."""
        rows = []
        if keywords:
            for keyword in keywords:
                like = f"%{keyword}%"
                rows.extend(self._mysql.fetchAll(ENRICHED_JOB_BY_KEYWORD_QUERY, (like, like, limit)) or [])
        else:
            rows.extend(self._mysql.fetchAll(RECENT_ENRICHED_JOBS_QUERY, (limit,)) or [])
        names: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for name in split_skill_names([row[0] if len(row) > 0 else None, row[1] if len(row) > 1 else None]):
                if name.lower() not in seen:
                    seen.add(name.lower())
                    names.append(name)
        added = 0
        for name in names:
            if self._mysql.executeAndCommit(INSERT_INFERRED_SKILL_QUERY, [name]):
                added += 1
        return added

    def _replace_skill_in_jobs(self, alias: str, canonical: str) -> None:
        like = f"%{alias}%"
        for table in SKILL_TABLES:
            rows = self._mysql.fetchAll(
                f"SELECT id, required_technologies, optional_technologies FROM {table} "
                "WHERE required_technologies LIKE %s OR optional_technologies LIKE %s", (like, like),
            )
            for row in rows or []:
                new_req = replace_skill_token(row[1], alias, canonical)
                new_opt = replace_skill_token(row[2], alias, canonical)
                if new_req is None and new_opt is None:
                    continue
                self._mysql.executeAndCommit(
                    f"UPDATE {table} SET required_technologies = %s, optional_technologies = %s WHERE id = %s",
                    [new_req if new_req is not None else row[1], new_opt if new_opt is not None else row[2], row[0]],
                )


def _first_column(rows) -> List[str]:
    return [row[0] for row in (rows or [])]
