from typing import List, Sequence

from commonlib.ai.ai_helpers import MAX_AI_ENRICH_ERROR_LEN
from commonlib.repositories.skill_repository import DESCRIPTION_AND_PATH_UPDATE, DESCRIPTION_UPDATE, get_skill_context
from commonlib.skill.skill_category import MAX_CATEGORY_LABELS, normalize_categories
from commonlib.skill.skill_learning_path import LearningPathLink, serialize_learning_path
from commonlib.skill.skill_names import replace_skill_token
from commonlib.sql.mysqlUtil import MysqlUtil

PENDING_ENRICHMENT_QUERY = (
    "SELECT name FROM job_skills WHERE (((ai_enriched = 0 OR ai_enriched IS NULL) AND verified = 1 "
    "AND (enrich_error IS NULL OR enrich_error = ''){description_filter}) "
    "OR enrich_requested = 1) ORDER BY enrich_requested DESC, modified DESC, name ASC LIMIT %s"
)
REQUESTED_ENRICHMENT_QUERY = "SELECT name FROM job_skills WHERE enrich_requested = 1 LIMIT 1"
REQUESTED_SKILL_NAMES_QUERY = "SELECT name FROM job_skills WHERE enrich_requested = 1 ORDER BY modified DESC, name ASC LIMIT %s"
REQUESTED_SKILL_NAME_SET_QUERY = "SELECT name FROM job_skills WHERE enrich_requested = 1"
EMPTY_DESCRIPTION_FILTER = " AND (description IS NULL OR description = '')"
PENDING_LEARNING_PATH_QUERY = (
    "SELECT name FROM job_skills WHERE ai_enriched = 1 "
    "AND (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) "
    "ORDER BY disabled ASC, name ASC LIMIT %s"
)
UPDATE_LEARNING_PATH_QUERY = (
    "UPDATE job_skills SET learning_path = %s WHERE LOWER(name) = LOWER(%s) "
    "AND (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0)"
)
PENDING_PRIORITY_QUERY = (
    "SELECT name FROM job_skills WHERE (((ai_enriched = 0 OR ai_enriched IS NULL) AND verified = 1 "
    "AND (enrich_error IS NULL OR enrich_error = '')"
    f"{EMPTY_DESCRIPTION_FILTER}) OR enrich_requested = 1) LIMIT 1"
)
AUTO_PENDING_ENRICHMENT_QUERY = (
    "SELECT name FROM job_skills WHERE (ai_enriched = 0 OR ai_enriched IS NULL) "
    "AND verified = 1 AND (enrich_error IS NULL OR enrich_error = ''){description_filter} "
    "ORDER BY modified DESC, name ASC LIMIT %s"
)
UNVERIFIED_SKILLS_QUERY = "SELECT name FROM job_skills WHERE COALESCE(verified,0) = 0 LIMIT 1"
FAIL_SKILL_QUERY = (
    "UPDATE job_skills SET ai_enriched = 1, enrich_requested = 0, enrich_error = %s "
    "WHERE LOWER(name) = LOWER(%s) AND (verified = 1 OR enrich_requested = 1)"
)
CATEGORIES_QUERY = "SELECT category FROM job_skills WHERE category IS NOT NULL AND category <> '' ORDER BY category"
PENDING_CATEGORY_REVIEW_QUERY = (
    "SELECT name FROM job_skills WHERE ai_enriched = 1 "
    "AND (category IS NULL OR TRIM(category) = '' OR LOWER(category) LIKE '%other%' OR LOWER(category) LIKE '%uncategorized%') "
    "ORDER BY disabled ASC, name ASC LIMIT %s"
)
SKILL_CATEGORY_INPUT_QUERY = "SELECT name, COALESCE(category, ''), COALESCE(description, '') FROM job_skills WHERE LOWER(name) = LOWER(%s)"
UPDATE_CATEGORY_QUERY = "UPDATE job_skills SET category = %s WHERE LOWER(name) = LOWER(%s)"
PENDING_DUPLICATE_NAMES_QUERY = "SELECT name FROM job_skills WHERE COALESCE(verified,0) = 0 ORDER BY enrich_requested DESC, name ASC LIMIT %s"
ALL_SKILL_NAMES_QUERY = "SELECT name FROM job_skills ORDER BY name"
MARK_SKILLS_VERIFIED_QUERY = "UPDATE job_skills SET verified = 1 WHERE LOWER(name) = LOWER(%s)"
SKILL_ROW_QUERY = "SELECT name, description, category, learning_path, ai_enriched, verified, enrich_requested FROM job_skills WHERE LOWER(name) = LOWER(%s)"
MERGE_SKILL_QUERY = (
    "UPDATE job_skills SET "
    "description = COALESCE(NULLIF(description, ''), %s), "
    "category = COALESCE(NULLIF(category, ''), %s), "
    "learning_path = CASE WHEN (learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) THEN %s ELSE learning_path END, "
    "ai_enriched = GREATEST(COALESCE(ai_enriched, 0), COALESCE(%s, 0)), "
    "verified = GREATEST(COALESCE(verified, 0), COALESCE(%s, 0)), "
    "enrich_requested = GREATEST(COALESCE(enrich_requested, 0), COALESCE(%s, 0)) WHERE LOWER(name) = LOWER(%s)"
)
DELETE_SKILL_QUERY = "DELETE FROM job_skills WHERE LOWER(name) = LOWER(%s)"
SKILL_TABLES = ("jobs", "job_snapshots")


def _fit_category(raw: str) -> str:
    """Normalize a category field and keep at most the allowed number of labels."""
    return ", ".join(normalize_categories(raw, max_labels=MAX_CATEGORY_LABELS))


class SkillRepository:
    """Every `job_skills` read/write performed by aiEnrichSkill.

    Services receive an instance and never touch `MysqlUtil` directly, so the SQL
    (and its guards) lives in one place and the service layer stays DB agnostic.
    """

    def __init__(self, mysql: MysqlUtil):
        self._mysql = mysql

    def fetch_requested_skill_names(self, limit: int, _empty_description_only: bool = False) -> List[str]:
        """Requested skills are enriched regardless of description; the extra parameter keeps the
        two-argument signature shared with `fetch_pending_skill_names` / `fetch_auto_pending_skill_names`."""
        return _first_column(self._mysql.fetchAll(REQUESTED_SKILL_NAMES_QUERY, (limit,)))

    def fetch_all_requested_skill_names(self) -> List[str]:
        """Unordered list used for change detection while generating; the covering index on
        `enrich_requested` avoids the row lookups and filesort of the ordered query."""
        return _first_column(self._mysql.fetchAll(REQUESTED_SKILL_NAME_SET_QUERY))

    def fetch_pending_skill_names(self, limit: int, empty_description_only: bool = False) -> List[str]:
        description_filter = EMPTY_DESCRIPTION_FILTER if empty_description_only else ""
        query = PENDING_ENRICHMENT_QUERY.format(description_filter=description_filter)
        return _first_column(self._mysql.fetchAll(query, (limit,)))

    def fetch_auto_pending_skill_names(self, limit: int, empty_description_only: bool = False) -> List[str]:
        description_filter = EMPTY_DESCRIPTION_FILTER if empty_description_only else ""
        query = AUTO_PENDING_ENRICHMENT_QUERY.format(description_filter=description_filter)
        return _first_column(self._mysql.fetchAll(query, (limit,)))

    def fetch_pending_learning_path_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_LEARNING_PATH_QUERY, (limit,)))

    def has_pending_enrichment(self) -> bool:
        """Whether tier 1 has work it can actually pick up (the same filter `run_pending_enrichment` uses)."""
        return bool(self._mysql.fetchAll(PENDING_PRIORITY_QUERY))

    def has_requested_enrichment(self) -> bool:
        """Whether the UI requested a skill; the worker stops other work and starts it next."""
        return bool(self._mysql.fetchAll(REQUESTED_ENRICHMENT_QUERY))

    def has_unverified_skills(self) -> bool:
        """Whether unverified skills still need the dedup/verify pass."""
        return bool(self._mysql.fetchAll(UNVERIFIED_SKILLS_QUERY))

    def fetch_skill_context(self, name: str) -> str:
        return get_skill_context(self._mysql, name)

    def fetch_pending_category_review_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_CATEGORY_REVIEW_QUERY, (limit,)))

    def fetch_skill_category_input(self, name: str) -> tuple[str, str, str] | None:
        row = self._mysql.fetchOne(SKILL_CATEGORY_INPUT_QUERY, name)
        return (row[0], row[1], row[2]) if row else None

    def save_category(self, name: str, category: str) -> None:
        self._mysql.executeAndCommit(UPDATE_CATEGORY_QUERY, [_fit_category(category), name])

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

    def fail_skill(self, name: str, reason: str) -> None:
        """Mark a skill the model could not describe as failed: `ai_enriched = 1` takes it out of the
        pending queue and `enrich_error` keeps the reason until the user retries it."""
        self._mysql.executeAndCommit(FAIL_SKILL_QUERY, [reason[:MAX_AI_ENRICH_ERROR_LEN], name])

    def save_learning_path(self, name: str, learning_path: Sequence[LearningPathLink | str]) -> None:
        self._mysql.executeAndCommit(UPDATE_LEARNING_PATH_QUERY, [serialize_learning_path(learning_path), name])

    def save_skill_result(self, name: str, description: str, category: str, learning_path: Sequence[LearningPathLink | str]) -> None:
        category = _fit_category(category)
        if learning_path:
            self._mysql.executeAndCommit(DESCRIPTION_AND_PATH_UPDATE, [description, category, serialize_learning_path(learning_path), name])
        else:
            self._mysql.executeAndCommit(DESCRIPTION_UPDATE, [description, category, name])

    def fetch_pending_duplicate_names(self, limit: int) -> List[str]:
        return _first_column(self._mysql.fetchAll(PENDING_DUPLICATE_NAMES_QUERY, (limit,)))

    def fetch_all_skill_names(self) -> List[str]:
        return _first_column(self._mysql.fetchAll(ALL_SKILL_NAMES_QUERY))

    def mark_skills_verified(self, names: Sequence[str]) -> None:
        for name in names:
            self._mysql.executeAndCommit(MARK_SKILLS_VERIFIED_QUERY, [name])

    def merge_skill(self, alias: str, canonical: str) -> bool:
        """Merge `alias` into `canonical`, delete the alias row and rename job tokens."""
        alias_row = self._mysql.fetchOne(SKILL_ROW_QUERY, alias)
        canonical_row = self._mysql.fetchOne(SKILL_ROW_QUERY, canonical)
        if not alias_row or not canonical_row or alias.lower() == canonical.lower():
            return False
        self._mysql.executeAndCommit(MERGE_SKILL_QUERY, [
            alias_row[1], alias_row[2], alias_row[3], alias_row[4], alias_row[5], alias_row[6], canonical_row[0]
        ])
        self._mysql.executeAndCommit(DELETE_SKILL_QUERY, [alias_row[0]])
        self._replace_skill_in_jobs(alias_row[0], canonical_row[0])
        return True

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
