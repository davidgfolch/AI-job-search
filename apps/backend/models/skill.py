from typing import Optional, List
from pydantic import BaseModel, field_validator
from commonlib.skill.skill_learning_path import LEARNING_PATH_SOURCES, SOURCE_UNKNOWN

SKILL_PAGE_SIZE = 20

class LearningPathLink(BaseModel):
    url: str
    source: str = SOURCE_UNKNOWN

    @field_validator("source")
    @classmethod
    def _known_source(cls, value: str) -> str:
        return value if value in LEARNING_PATH_SOURCES else SOURCE_UNKNOWN

class SkillBase(BaseModel):
    name: str
    description: Optional[str] = None
    learning_path: Optional[List[LearningPathLink]] = None
    disabled: Optional[bool] = False
    ai_enriched: Optional[bool] = False
    enrich_requested: Optional[bool] = False
    enrich_error: Optional[str] = None
    verified: Optional[bool] = True
    category: Optional[str] = None

    @field_validator("learning_path", mode="before")
    @classmethod
    def _coerce_legacy_links(cls, value):
        if not isinstance(value, list):
            return value
        return [{"url": item, "source": SOURCE_UNKNOWN} if isinstance(item, str) else item for item in value]

class Skill(SkillBase):
    pass

class SkillCreate(SkillBase):
    pass

class SkillUpdate(SkillBase):
    name: Optional[str] = None
    disabled: Optional[bool] = None
    ai_enriched: Optional[bool] = None
    enrich_requested: Optional[bool] = None
    enrich_error: Optional[str] = None
    verified: Optional[bool] = None


class SkillsListParams(BaseModel):
    """Parameters for paginated skills list requests."""
    page: int = 1
    size: int = 20
    verified: Optional[bool] = None
    ai_enriched: Optional[bool] = None
    enrich_requested: Optional[bool] = None
    disabled: Optional[bool] = None
    category: Optional[str] = None


class SkillsListResponse(BaseModel):
    """Response model for paginated skills list endpoint."""
    items: List[Skill]
    total: int
    page: int
    size: int
