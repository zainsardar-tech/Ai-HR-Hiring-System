from __future__ import annotations

from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import Application
from schemas import (
    AnalyticsRead,
    ApplicationRead,
    CandidateCreate,
    CompanyCreate,
    CompanyRead,
    JobCreate,
    ScoreRunRequest,
)
from service import ATSPlatformService


app = FastAPI(title="AI HR Hiring System API", version="1.0.0")


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)


def tenant_guard(path_company_id: str, x_company_id: str | None) -> None:
    if not x_company_id or x_company_id != path_company_id:
        raise HTTPException(status_code=403, detail="Tenant mismatch")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/companies", response_model=CompanyRead)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)) -> CompanyRead:
    svc = ATSPlatformService(db)
    try:
        company = svc.create_company(payload.model_dump())
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Company already exists") from exc
    return CompanyRead.model_validate(company)


@app.post("/companies/{company_id}/jobs")
def create_job(
    company_id: str,
    payload: JobCreate,
    db: Session = Depends(get_db),
    x_company_id: Annotated[str | None, Header()] = None,
) -> dict:
    tenant_guard(company_id, x_company_id)
    svc = ATSPlatformService(db)
    try:
        job = svc.create_job(company_id=company_id, payload=payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Job already exists") from exc
    return {"job_id": job.id, "company_id": job.company_id, "title": job.title}


@app.post("/companies/{company_id}/candidates")
def create_candidate(
    company_id: str,
    payload: CandidateCreate,
    db: Session = Depends(get_db),
    x_company_id: Annotated[str | None, Header()] = None,
) -> dict:
    tenant_guard(company_id, x_company_id)
    svc = ATSPlatformService(db)
    try:
        candidate = svc.create_candidate(company_id=company_id, payload=payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Candidate already exists or email is duplicated") from exc
    return {
        "candidate_id": candidate.id,
        "company_id": candidate.company_id,
        "name": candidate.name,
        "email": candidate.email,
    }


@app.post("/companies/{company_id}/jobs/{job_id}/score")
def run_scoring(
    company_id: str,
    job_id: str,
    payload: ScoreRunRequest,
    db: Session = Depends(get_db),
    x_company_id: Annotated[str | None, Header()] = None,
) -> dict:
    tenant_guard(company_id, x_company_id)
    svc = ATSPlatformService(db)
    try:
        return svc.run_scoring(
            company_id=company_id,
            job_id=job_id,
            candidate_ids=payload.candidate_ids,
            scoring_criteria=payload.scoring_criteria,
            automation_features=payload.automation_features,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/companies/{company_id}/jobs/{job_id}/applications", response_model=list[ApplicationRead])
def list_applications(
    company_id: str,
    job_id: str,
    db: Session = Depends(get_db),
    x_company_id: Annotated[str | None, Header()] = None,
) -> list[Application]:
    tenant_guard(company_id, x_company_id)
    svc = ATSPlatformService(db)
    try:
        return svc.list_applications(company_id=company_id, job_id=job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/companies/{company_id}/analytics", response_model=AnalyticsRead)
def company_analytics(
    company_id: str,
    db: Session = Depends(get_db),
    x_company_id: Annotated[str | None, Header()] = None,
) -> dict:
    tenant_guard(company_id, x_company_id)
    svc = ATSPlatformService(db)
    try:
        return svc.analytics(company_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
