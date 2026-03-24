from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CompanyCreate(BaseModel):
    company_id: str = Field(min_length=2)
    company_name: str = Field(min_length=2)
    subscription_plan: Literal["free", "pro", "enterprise"] = "free"
    company_context: str = ""
    features_enabled: list[str] = Field(default_factory=list)


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    subscription_plan: str
    company_context: str
    features_enabled: list[str]


class JobCreate(BaseModel):
    job_id: str
    title: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_level: Literal["junior", "mid", "senior"]


class CandidateCreate(BaseModel):
    candidate_id: str
    name: str
    email: str
    cv_text: str
    source: Literal["LinkedIn", "Website", "Referral", "Upload"]


class ScoreRunRequest(BaseModel):
    candidate_ids: list[str] | None = None
    scoring_criteria: dict[str, int] = Field(default_factory=dict)
    automation_features: dict[str, Any] = Field(
        default_factory=lambda: {
            "auto_shortlisting": "score > 75",
            "auto_rejection": "score < 50",
            "auto_stage_movement": True,
        }
    )


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    job_id: str
    candidate_id: str
    stage: str
    score: float
    confidence_score: int
    risk_flags: list[str]
    summary: str
    tags: list[str]
    decision: str


class AnalyticsRead(BaseModel):
    dashboard_summary: dict[str, Any]
    analytics: dict[str, Any]
    top_candidates: list[dict[str, Any]]
