from typing import List, Optional, Dict, Any
import re
from commonlib.observability import get_logger
from commonlib.skill.skill_names import clean_skill_name, is_valid_skill_name
from repositories.skills_repository import SkillsRepository
from models.skill import Skill, SkillsListResponse, SKILL_PAGE_SIZE
from services.skill_category_review_service import generate_category_review

logger = get_logger("backend.services.skills_service")

class SkillsService:
    def __init__(self):
        self.repository = SkillsRepository()

    def _normalize_skill_name(self, name: str) -> str:
        cleaned = clean_skill_name(re.sub(r'[^a-zA-Z0-9\s\+\.#]', ' ', name))
        return re.sub(r'\s+', ' ', cleaned).strip().title()

    def _find_skill_by_name(self, name: str) -> tuple[str, Optional[Dict[str, Any]]]:
        existing = self.repository.find_by_name_case_insensitive(name)
        if existing:
            return existing['name'], existing
        normalized_name = self._normalize_skill_name(name)
        return normalized_name, self.repository.find_by_name_case_insensitive(normalized_name)

    def list_skills(self, page: int = 1, size: int = SKILL_PAGE_SIZE, verified: Optional[bool] = None,
                    ai_enriched: Optional[bool] = None, enrich_requested: Optional[bool] = None,
                    disabled: Optional[bool] = None, category: Optional[str] = None) -> SkillsListResponse:
        params = {
            'page': page,
            'size': size,
            'verified': verified,
            'ai_enriched': ai_enriched,
            'enrich_requested': enrich_requested,
            'disabled': disabled,
            'category': category,
        }
        result = self.repository.list_skills(params)
        return SkillsListResponse(
            items=result['items'],
            total=result['total'],
            page=result['page'],
            size=result['size'],
        )

    def create_skill(self, skill: Skill) -> str:
        normalized_name, existing = self._find_skill_by_name(skill.name)
        if existing:
            return existing['name']
        if not is_valid_skill_name(normalized_name):
            raise ValueError(f"Invalid skill name: {skill.name!r}")
        skill.name = normalized_name
        return self.repository.create_skill(skill)

    def update_skill(self, name: str, update_data: Dict[str, Any]) -> Optional[str]:
        _, existing = self._find_skill_by_name(name)
        if not existing:
            return None
        return self.repository.update_skill(existing['name'], update_data)

    def review_category(self, name: str) -> Optional[str]:
        """Force a category review for one skill; returns None when the skill does not exist."""
        _, existing = self._find_skill_by_name(name)
        if not existing:
            return None
        try:
            context = self.repository.fetch_skill_context(existing['name'])
        except Exception:
            context = ""
        vocabulary = ", ".join(self.repository.fetch_categories())
        category = generate_category_review(
            existing['name'], existing.get('category') or "", existing.get('description') or "", context, vocabulary
        )
        if category:
            self.repository.update_skill(existing['name'], {"category": category})
        return category

    def delete_skill(self, name: str) -> bool:
        _, existing = self._find_skill_by_name(name)
        if not existing:
            return False
        return self.repository.delete_skill(existing['name'])

    def bulk_update_skills(self, names: List[str], update_data: Dict[str, Any]) -> int:
        return self.repository.update_skills_by_names(names, update_data)

    def bulk_delete_skills(self, names: List[str]) -> int:
        return self.repository.delete_skills_by_names(names)

    def bulk_create_skills(self, skills: List[Skill]) -> int:
        count = 0
        for skill in skills:
            original_name = skill.name
            try:
                normalized_name = self._normalize_skill_name(skill.name)
                if not is_valid_skill_name(normalized_name):
                    logger.warning("skills.invalid_name", skill=original_name)
                    continue
                skill.name = normalized_name
                existing = self.repository.update_skill(skill.name, {
                    "description": skill.description,
                    "learning_path": skill.learning_path,
                    "disabled": skill.disabled
                })
                if not existing:
                    self.repository.create_skill(skill)
                count += 1
            except Exception as e:
                logger.exception("skills.save_failed", error=str(e), skill=original_name)
        return count
