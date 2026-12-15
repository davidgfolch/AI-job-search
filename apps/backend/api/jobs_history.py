from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from services.salary_history_service import SalaryHistoryService

router = APIRouter()


class SalaryUpdate(BaseModel):
    salary: str = Field(min_length=1, max_length=200)


def get_service():
    return SalaryHistoryService()


@router.get("/{job_id}/history")
def get_job_history(job_id: int, service: SalaryHistoryService = Depends(get_service)):
    return service.get_job_history(job_id)


@router.get("/history/by-company")
def get_company_history(company: str = Query(...), service: SalaryHistoryService = Depends(get_service)):
    return service.get_company_history(company)


@router.patch("/history/{record_id}")
def update_history_record(record_id: str, payload: SalaryUpdate, service: SalaryHistoryService = Depends(get_service)):
    if not service.update_salary(record_id, payload.salary):
        raise HTTPException(status_code=404, detail="Salary history record not found")
    return {"updated": 1}


@router.delete("/history/{record_id}")
def delete_history_record(record_id: str, service: SalaryHistoryService = Depends(get_service)):
    if not service.delete_record(record_id):
        raise HTTPException(status_code=404, detail="Salary history record not found")
    return {"deleted": 1}
