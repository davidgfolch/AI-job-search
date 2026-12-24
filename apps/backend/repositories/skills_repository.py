import json
from typing import List, Optional, Dict, Any
from commonlib.observability import get_logger
from commonlib.repositories.skill_repository import get_skill_context
from commonlib.skill.skill_category import normalize_categories
from commonlib.skill.skill_learning_path import learning_path_as_dicts, serialize_learning_path
from commonlib.sql.mysqlUtil import MysqlUtil, getConnection
from models.skill import Skill, SKILL_PAGE_SIZE

logger = get_logger("backend.repositories.skills_repository")

SKILL_COLUMNS = "name, description, learning_path, disabled, ai_enriched, category, enrich_requested, verified, enrich_error"
CATEGORIES_QUERY = "SELECT category FROM job_skills WHERE category IS NOT NULL AND category <> '' ORDER BY category"
FIND_SKILL_QUERY = f"SELECT {SKILL_COLUMNS} FROM job_skills WHERE LOWER(name) = LOWER(%s)"
FILTER_COLUMNS = ("verified", "ai_enriched", "enrich_requested", "disabled")
SCALAR_SKILL_FIELDS = ('description', 'disabled', 'ai_enriched', 'enrich_requested', 'enrich_error', 'category', 'verified')

def _parse_learning_path(raw, skill: str, source: str) -> List[dict]:
    if raw:
        try:
            json.loads(raw) if isinstance(raw, str) else raw
        except (ValueError, TypeError) as exc:
            logger.warning("skills.parse_failed", error=str(exc), skill=skill, field="learning_path", source=source)
    return learning_path_as_dicts(raw)

def _row_verified(row) -> bool:
    return bool(row[7]) if len(row) > 7 and row[7] is not None else True

def _row_enrich_error(row) -> Optional[str]:
    return row[8] if len(row) > 8 else None

def _row_to_skill(row) -> Skill:
    return Skill(
        name=row[0],
        description=row[1] or "",
        learning_path=_parse_learning_path(row[2], row[0], "list_skills"),
        disabled=bool(row[3]),
        ai_enriched=bool(row[4]) if row[4] is not None else False,
        category=row[5],
        enrich_requested=bool(row[6]) if row[6] is not None else False,
        verified=_row_verified(row),
        enrich_error=_row_enrich_error(row),
    )

def _build_skills_where_clauses(params: dict) -> tuple[list[str], list]:
    clauses: list[str] = []
    filter_values: list = []
    for column in FILTER_COLUMNS:
        value = params.get(column)
        if value is not None:
            clauses.append(f"{column} = %s")
            filter_values.append(1 if value else 0)
    categories = [item.strip() for item in (params.get('category') or '').split(',') if item.strip()]
    if categories:
        clauses.append(f"category IN ({', '.join(['%s'] * len(categories))})")
        filter_values.extend(categories)
    return clauses, filter_values


class SkillsRepository:
    def get_db(self):
        return MysqlUtil(getConnection())

    def fetch_skill_context(self, name: str) -> str:
        with self.get_db() as db:
            return get_skill_context(db, name)

    def fetch_categories(self) -> List[str]:
        with self.get_db() as db:
            names: List[str] = []
            seen: set[str] = set()
            for row in db.fetchAll(CATEGORIES_QUERY):
                for category in normalize_categories(row[0]):
                    if category.lower() not in seen:
                        seen.add(category.lower())
                        names.append(category)
            return names

    def list_skills(self, params: dict | None = None) -> dict:
        params = params or {}
        page = params.get('page', 1)
        size = params.get('size', SKILL_PAGE_SIZE)
        clauses, filter_values = _build_skills_where_clauses(params)
        where = " AND ".join(clauses) if clauses else "1=1"
        query = f"SELECT {SKILL_COLUMNS} FROM job_skills WHERE {where} ORDER BY name LIMIT %s OFFSET %s"
        with self.get_db() as db:
            total = db.count(f"SELECT COUNT(*) FROM job_skills WHERE {where}", filter_values)
            rows = db.fetchAll(query, filter_values + [size, (page - 1) * size])
        return {'items': [_row_to_skill(row) for row in rows], 'total': total, 'page': page, 'size': size}

    def find_by_name_case_insensitive(self, name: str) -> Optional[Dict[str, Any]]:
        with self.get_db() as db:
            row = db.fetchOne(FIND_SKILL_QUERY, name)
            if not row:
                return None
            return {
                'name': row[0],
                'description': row[1] or "",
                'learning_path': _parse_learning_path(row[2], row[0], "find_by_name"),
                'disabled': bool(row[3]),
                'ai_enriched': bool(row[4]) if row[4] is not None else False,
                'category': row[5],
                'enrich_requested': bool(row[6]) if row[6] is not None else False,
                'verified': _row_verified(row),
                'enrich_error': _row_enrich_error(row),
            }

    def create_skill(self, skill: Skill) -> str:
        query = f"INSERT INTO job_skills ({SKILL_COLUMNS}) VALUES ({', '.join(['%s'] * 9)})"
        params = [skill.name, skill.description, serialize_learning_path(skill.learning_path), skill.disabled,
                  skill.ai_enriched, skill.category, skill.enrich_requested, skill.verified, skill.enrich_error]
        with self.get_db() as db:
            db.executeAndCommit(query, params)
        return skill.name

    def update_skill(self, name: str, update_data: Dict[str, Any]) -> Optional[str]:
        updates = {field: update_data[field] for field in SCALAR_SKILL_FIELDS if field in update_data}
        if 'learning_path' in update_data:
            updates['learning_path'] = serialize_learning_path(update_data['learning_path'])
        if not updates:
            return name
        with self.get_db() as db:
            check = db.fetchOne("SELECT name FROM job_skills WHERE LOWER(name) = LOWER(%s)", name)
            if not check:
                return None
            set_clauses = [f"{field} = %s" for field in updates]
            query = f"UPDATE job_skills SET {', '.join(set_clauses)} WHERE LOWER(name) = LOWER(%s)"
            db.executeAndCommit(query, [*updates.values(), name])
        return name

    def delete_skill(self, name: str) -> bool:
        with self.get_db() as db:
            affected = db.executeAndCommit("DELETE FROM job_skills WHERE LOWER(name) = LOWER(%s)", [name])
            return affected > 0

    def update_skills_by_names(self, names: List[str], update_data: Dict[str, Any]) -> int:
        updates = {field: update_data[field] for field in SCALAR_SKILL_FIELDS if field in update_data}
        if 'learning_path' in update_data:
            updates['learning_path'] = serialize_learning_path(update_data['learning_path'])
        if not names or not updates:
            return 0
        set_clauses = [f"{field} = %s" for field in updates]
        placeholders = ', '.join(['%s'] * len(names))
        query = f"UPDATE job_skills SET {', '.join(set_clauses)} WHERE name IN ({placeholders})"
        with self.get_db() as db:
            return db.executeAndCommit(query, [*updates.values(), *names])

    def delete_skills_by_names(self, names: List[str]) -> int:
        if not names:
            return 0
        placeholders = ', '.join(['%s'] * len(names))
        with self.get_db() as db:
            return db.executeAndCommit(f"DELETE FROM job_skills WHERE name IN ({placeholders})", names)
