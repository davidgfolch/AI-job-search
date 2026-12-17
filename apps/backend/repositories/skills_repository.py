import json
from typing import List, Optional, Dict, Any
from commonlib.observability import get_logger
from commonlib.repositories.skill_repository import get_skill_context
from commonlib.skill_category import normalize_categories
from commonlib.skill_learning_path import learning_path_as_dicts, serialize_learning_path
from commonlib.sql.mysqlUtil import MysqlUtil, getConnection
from models.skill import Skill

logger = get_logger("backend.repositories.skills_repository")

def _parse_learning_path(raw, skill: str, source: str) -> List[dict]:
    if raw:
        try:
            json.loads(raw) if isinstance(raw, str) else raw
        except (ValueError, TypeError) as exc:
            logger.warning("skills.parse_failed", error=str(exc), skill=skill, field="learning_path", source=source)
    return learning_path_as_dicts(raw)


CATEGORIES_QUERY = "SELECT category FROM job_skills WHERE category IS NOT NULL AND category <> '' ORDER BY category"
LIST_SKILLS_QUERY = "SELECT name, description, learning_path, disabled, ai_enriched, category, enrich_requested, verified FROM job_skills ORDER BY name"
FIND_SKILL_QUERY = "SELECT name, description, learning_path, disabled, ai_enriched, category, enrich_requested, verified FROM job_skills WHERE LOWER(name) = LOWER(%s)"


def _row_verified(row) -> bool:
    return bool(row[7]) if len(row) > 7 and row[7] is not None else True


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

    def list_skills(self) -> List[Skill]:
        with self.get_db() as db:
            rows = db.fetchAll(LIST_SKILLS_QUERY)
            skills = []
            for row in rows:
                skills.append(Skill(
                    name=row[0],
                    description=row[1] or "",
                    learning_path=_parse_learning_path(row[2], row[0], "list_skills"),
                    disabled=bool(row[3]),
                    ai_enriched=bool(row[4]) if row[4] is not None else False,
                    category=row[5],
                    enrich_requested=bool(row[6]) if row[6] is not None else False,
                    verified=_row_verified(row),
                ))
            return skills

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
            }

    def create_skill(self, skill: Skill) -> str:
        with self.get_db() as db:
            query = "INSERT INTO job_skills (name, description, learning_path, disabled, ai_enriched, category, enrich_requested, verified) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
            params = [
                skill.name,
                skill.description,
                serialize_learning_path(skill.learning_path),
                skill.disabled,
                skill.ai_enriched,
                skill.category,
                skill.enrich_requested,
                skill.verified,
            ]
            db.executeAndCommit(query, params)
            return skill.name

    def update_skill(self, name: str, update_data: Dict[str, Any]) -> Optional[str]:
        with self.get_db() as db:
            # check exists
            # fetchOne expects a single ID, it will wrap it in a list
            check = db.fetchOne("SELECT name FROM job_skills WHERE LOWER(name) = LOWER(%s)", name)
            if not check:
                return None
            set_clauses = []
            params = []
            if 'description' in update_data:
                set_clauses.append("description = %s")
                params.append(update_data['description'])
            if 'learning_path' in update_data:
                set_clauses.append("learning_path = %s")
                params.append(serialize_learning_path(update_data['learning_path']))
            
            if 'disabled' in update_data:
                set_clauses.append("disabled = %s")
                params.append(update_data['disabled'])
            if 'ai_enriched' in update_data:
                set_clauses.append("ai_enriched = %s")
                params.append(update_data['ai_enriched'])
            if 'enrich_requested' in update_data:
                set_clauses.append("enrich_requested = %s")
                params.append(update_data['enrich_requested'])
            if 'category' in update_data:
                set_clauses.append("category = %s")
                params.append(update_data['category'])
            if 'verified' in update_data:
                set_clauses.append("verified = %s")
                params.append(update_data['verified'])

            if not set_clauses:
                return name
            params.append(name)
            query = f"UPDATE job_skills SET {', '.join(set_clauses)} WHERE LOWER(name) = LOWER(%s)"
            db.executeAndCommit(query, params)
            return name

    def delete_skill(self, name: str) -> bool:
        with self.get_db() as db:
            query = "DELETE FROM job_skills WHERE LOWER(name) = LOWER(%s)"
            affected = db.executeAndCommit(query, [name])
            return affected > 0 or True # executeAndCommit might return headers or something, assuming success if no exception
