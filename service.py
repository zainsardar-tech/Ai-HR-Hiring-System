from __future__ import annotations

from collections import Counter
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ats_engine import MultiTenantATS
from models import Application, AuditLog, Candidate, Company, Job
from semantic_scorer import EmbeddingSemanticScorer


DEFAULT_SCORING_CRITERIA = {
    "skills_match": 25,
    "semantic_match": 20,
    "experience": 15,
    "projects": 10,
    "tools_stack": 10,
    "achievements": 5,
    "education": 5,
    "communication": 5,
    "culture_fit": 5,
}


class ATSPlatformService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.engine = MultiTenantATS(semantic_scorer=EmbeddingSemanticScorer())

    def create_company(self, payload: dict[str, Any]) -> Company:
        company = Company(
            id=payload["company_id"],
            name=payload["company_name"],
            subscription_plan=payload["subscription_plan"],
            company_context=payload.get("company_context", ""),
            features_enabled=payload.get("features_enabled", []),
        )
        self.db.add(company)
        self._add_audit(company_id=company.id, action="company_created", entity_type="company", entity_id=company.id, details=payload)
        self.db.commit()
        self.db.refresh(company)
        return company

    def create_job(self, company_id: str, payload: dict[str, Any]) -> Job:
        self._get_company(company_id)
        job = Job(
            id=payload["job_id"],
            company_id=company_id,
            title=payload["title"],
            description=payload["description"],
            required_skills=payload.get("required_skills", []),
            preferred_skills=payload.get("preferred_skills", []),
            experience_level=payload["experience_level"],
        )
        self.db.add(job)
        self._add_audit(company_id=company_id, action="job_created", entity_type="job", entity_id=job.id, details=payload)
        self.db.commit()
        self.db.refresh(job)
        return job

    def create_candidate(self, company_id: str, payload: dict[str, Any]) -> Candidate:
        self._get_company(company_id)
        candidate = Candidate(
            id=payload["candidate_id"],
            company_id=company_id,
            name=payload["name"],
            email=payload["email"],
            cv_text=payload["cv_text"],
            source=payload["source"],
        )
        self.db.add(candidate)
        self._add_audit(
            company_id=company_id,
            action="candidate_created",
            entity_type="candidate",
            entity_id=candidate.id,
            details={"source": payload.get("source", "Upload")},
        )
        self.db.commit()
        self.db.refresh(candidate)
        return candidate

    def run_scoring(
        self,
        company_id: str,
        job_id: str,
        candidate_ids: list[str] | None,
        scoring_criteria: dict[str, int],
        automation_features: dict[str, Any],
    ) -> dict[str, Any]:
        company = self._get_company(company_id)
        job = self._get_job(company_id, job_id)

        candidates_stmt = select(Candidate).where(Candidate.company_id == company_id)
        if candidate_ids:
            candidates_stmt = candidates_stmt.where(Candidate.id.in_(candidate_ids))

        candidates = list(self.db.scalars(candidates_stmt).all())
        if not candidates:
            raise ValueError("No candidates found for scoring")

        payload = {
            "system_role": "You are a SaaS-grade AI HR platform assistant.",
            "multi_tenant_context": {
                "company_id": company.id,
                "company_name": company.name,
                "subscription_plan": company.subscription_plan,
                "company_context": company.company_context,
                "features_enabled": company.features_enabled,
            },
            "input_format": {
                "job": {
                    "job_id": job.id,
                    "title": job.title,
                    "description": job.description,
                    "required_skills": job.required_skills,
                    "preferred_skills": job.preferred_skills,
                    "experience_level": job.experience_level,
                },
                "candidates": [
                    {
                        "candidate_id": c.id,
                        "name": c.name,
                        "email": c.email,
                        "cv_text": c.cv_text,
                        "source": c.source,
                    }
                    for c in candidates
                ],
            },
            "scoring_criteria": scoring_criteria or DEFAULT_SCORING_CRITERIA,
            "automation_features": automation_features,
        }

        output = self.engine.process(payload)
        self._upsert_applications(company_id=company_id, job_id=job_id, output=output)
        self.db.commit()
        return output

    def list_applications(self, company_id: str, job_id: str) -> list[Application]:
        self._get_job(company_id, job_id)
        stmt = select(Application).where(
            Application.company_id == company_id,
            Application.job_id == job_id,
        )
        return list(self.db.scalars(stmt).all())

    def analytics(self, company_id: str) -> dict[str, Any]:
        self._get_company(company_id)
        stmt = select(Application).where(Application.company_id == company_id)
        applications = list(self.db.scalars(stmt).all())

        if not applications:
            return {
                "dashboard_summary": {
                    "total_candidates": 0,
                    "shortlisted": 0,
                    "rejected": 0,
                    "avg_score": 0,
                },
                "analytics": {
                    "top_skills_distribution": [],
                    "average_experience": 0,
                    "pipeline_conversion_rates": {
                        "applied_to_shortlisted": "0%",
                        "shortlisted_to_hired": "0%",
                    },
                },
                "top_candidates": [],
            }

        scores = [a.score for a in applications]
        experiences = []
        skill_counter = Counter()
        for app in applications:
            exp = self.engine._extract_numeric_experience_from_summary(app.summary)
            if exp is not None:
                experiences.append(exp)
            for tag in app.tags:
                if tag.startswith("skill:"):
                    skill_counter[tag.replace("skill:", "")] += 1

        avg_exp = round(mean(experiences), 2) if experiences else 0

        shortlisted = sum(1 for a in applications if a.stage in {"Shortlisted", "Interview", "Hired"})
        hired = sum(1 for a in applications if a.stage == "Hired")
        rejected = sum(1 for a in applications if a.stage == "Rejected")

        top_candidates = sorted(
            [
                {
                    "candidate_id": a.candidate_id,
                    "job_id": a.job_id,
                    "score": round(a.score, 2),
                    "decision": a.decision,
                    "stage": a.stage,
                }
                for a in applications
            ],
            key=lambda row: row["score"],
            reverse=True,
        )[:10]

        return {
            "dashboard_summary": {
                "total_candidates": len(applications),
                "shortlisted": shortlisted,
                "rejected": rejected,
                "avg_score": round(mean(scores), 2),
            },
            "analytics": {
                "top_skills_distribution": [f"{k}:{v}" for k, v in skill_counter.most_common(8)],
                "average_experience": avg_exp,
                "pipeline_conversion_rates": {
                    "applied_to_shortlisted": f"{(shortlisted / len(applications)) * 100:.2f}%",
                    "shortlisted_to_hired": f"{((hired / shortlisted) * 100) if shortlisted else 0:.2f}%",
                },
            },
            "top_candidates": top_candidates,
        }

    def _upsert_applications(self, company_id: str, job_id: str, output: dict[str, Any]) -> None:
        decision_map = {row["candidate_id"]: row for row in output.get("hiring_decisions", [])}

        for candidate in output.get("candidates", []):
            candidate_id = candidate["candidate_id"]
            decision_row = decision_map.get(candidate_id, {})

            stmt = select(Application).where(
                Application.company_id == company_id,
                Application.job_id == job_id,
                Application.candidate_id == candidate_id,
            )
            existing = self.db.scalars(stmt).one_or_none()

            if existing is None:
                existing = Application(
                    company_id=company_id,
                    job_id=job_id,
                    candidate_id=candidate_id,
                )
                self.db.add(existing)

            existing.stage = candidate["stage"]
            existing.score = float(candidate["score"])
            existing.confidence_score = int(candidate["confidence_score"])
            existing.risk_flags = candidate["risk_flags"]
            existing.summary = candidate["summary"]
            existing.tags = candidate["tags"]
            existing.decision = decision_row.get("decision", "Consider")

        for audit in output.get("meta", {}).get("audit_trail", []):
            entity_id = f"{audit.get('job_id', job_id)}:{audit.get('candidate_id', 'unknown')}"
            for action in audit.get("actions", []):
                self._add_audit(
                    company_id=company_id,
                    action=action,
                    entity_type="application",
                    entity_id=entity_id,
                    details=audit,
                )

    def _add_audit(self, company_id: str, action: str, entity_type: str, entity_id: str, details: dict[str, Any]) -> None:
        self.db.add(
            AuditLog(
                company_id=company_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details=details,
            )
        )

    def _get_company(self, company_id: str) -> Company:
        stmt = select(Company).where(Company.id == company_id)
        company = self.db.scalars(stmt).one_or_none()
        if company is None:
            raise ValueError("Company not found")
        return company

    def _get_job(self, company_id: str, job_id: str) -> Job:
        stmt = select(Job).where(Job.id == job_id, Job.company_id == company_id)
        job = self.db.scalars(stmt).one_or_none()
        if job is None:
            raise ValueError("Job not found for company")
        return job
