from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from models.skill import Skill, SkillCreate, SkillUpdate, SkillsListResponse
from services.skills_service import SkillsService

router = APIRouter()

class BulkSkillUpdate(BaseModel):
    names: List[str]
    updates: SkillUpdate

class BulkSkillDelete(BaseModel):
    names: List[str]

def get_service():
    return SkillsService()

service = get_service()

@router.get("", response_model=SkillsListResponse)
def list_skills(
    page: int = Query(1, ge=1),
    size: int = Query(500, ge=1, le=500),
    verified: Optional[bool] = Query(None, description="Filter by verified status"),
    ai_enriched: Optional[bool] = Query(None, description="Filter by AI enrichment status"),
    enrich_requested: Optional[bool] = Query(None, description="Filter by enrich requested status"),
    disabled: Optional[bool] = Query(None, description="Filter by disabled status"),
    category: Optional[str] = Query(None, description="Comma-separated categories"),
    service: SkillsService = Depends(get_service),
):
    return service.list_skills(
        page=page,
        size=size,
        verified=verified,
        ai_enriched=ai_enriched,
        enrich_requested=enrich_requested,
        disabled=disabled,
        category=category,
    )

@router.post("", response_model=int)
def bulk_create_skills(skills: List[Skill]):
    return service.bulk_create_skills(skills)

@router.post("/bulk", response_model=dict)
def bulk_update_skills(payload: BulkSkillUpdate):
    return {"updated": service.bulk_update_skills(payload.names, payload.updates.model_dump(exclude_unset=True))}

@router.post("/bulk/delete", response_model=dict)
def bulk_delete_skills(payload: BulkSkillDelete):
    return {"deleted": service.bulk_delete_skills(payload.names)}

@router.get("/{name:path}", response_model=Skill)
def get_skill(name: str):
    _, existing = service._find_skill_by_name(name)
    if not existing:
        raise HTTPException(status_code=404, detail="Skill not found")
    return existing

@router.post("/{name:path}/review-category", response_model=str)
def review_skill_category(name: str):
    category = service.review_category(name)
    if category is None:
        raise HTTPException(status_code=404, detail="Skill not found")
    if not category:
        raise HTTPException(status_code=502, detail="Category review returned no label")
    return category


@router.post("/{name:path}", response_model=str)
def create_skill(name: str, skill: SkillCreate):
    if name != skill.name:
        raise HTTPException(status_code=400, detail="Name mismatch")
    existing = service.repository.find_by_name_case_insensitive(skill.name)
    if existing:
        raise HTTPException(status_code=409, detail="Skill already exists")
    try:
        return service.create_skill(skill)
    except ValueError as ex:
        raise HTTPException(status_code=400, detail=str(ex)) from ex

@router.put("/{name:path}", response_model=str)
def update_skill(name: str, skill_update: SkillUpdate):
    updated = service.update_skill(name, skill_update.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Skill not found")
    return updated

@router.delete("/{name:path}")
def delete_skill(name: str):
    success = service.delete_skill(name)
    if not success:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"status": "success"}
