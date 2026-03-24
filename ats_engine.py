from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import mean
from typing import Any, Protocol


PLAN_FEATURES: dict[str, set[str]] = {
    "free": {"cv_parsing", "semantic_scoring", "pipeline_tracking"},
    "pro": {
        "cv_parsing",
        "semantic_scoring",
        "ai_interviewer",
        "email_automation",
        "analytics",
        "pipeline_tracking",
        "talent_pool",
    },
    "enterprise": {
        "cv_parsing",
        "semantic_scoring",
        "ai_interviewer",
        "email_automation",
        "analytics",
        "talent_pool",
        "pipeline_tracking",
    },
}

DEFAULT_SKILL_SYNONYMS: dict[str, set[str]] = {
    "python": {"python", "py", "django", "flask", "fastapi"},
    "javascript": {"javascript", "js", "node", "nodejs", "react", "typescript", "ts"},
    "machine learning": {"machine learning", "ml", "ai", "deep learning", "pytorch", "tensorflow"},
    "sql": {"sql", "postgres", "mysql", "sqlite", "database"},
    "aws": {"aws", "amazon web services", "ec2", "s3", "lambda"},
    "docker": {"docker", "container", "kubernetes", "k8s"},
}

INTERVIEW_QUESTION_TEMPLATES = {
    "technical": [
        "Walk me through how you implemented {topic} in a real project and what trade-offs you made.",
        "If you had to scale a solution using {topic} for 10x traffic, what would you change first?",
        "Describe a production issue you solved that involved {topic}. How did you debug it?",
    ],
    "behavioral": [
        "Tell me about a time you had to resolve conflict in a team while delivering a project.",
        "Describe a situation where requirements were ambiguous. How did you align stakeholders?",
        "Share an example of when you received critical feedback and how it changed your work.",
    ],
    "scenario": [
        "Imagine the team needs to ship a feature in two weeks with quality constraints. How would you plan execution?",
        "You are assigned to an unfamiliar codebase with a critical bug. What is your first 48-hour approach?",
    ],
}


@dataclass
class ParsedCV:
    skills: list[str]
    experience_years: float | None
    projects: list[str]
    education: list[str]
    tools: list[str]
    achievements: list[str]


class SemanticScorer(Protocol):
    def score(self, job_text: str, cv_text: str, target_skills: list[str]) -> float:
        ...


class MultiTenantATS:
    def __init__(self, semantic_scorer: SemanticScorer | None = None) -> None:
        self.talent_pool: dict[str, dict[str, dict[str, Any]]] = {}
        self.semantic_scorer = semantic_scorer

    def process(self, payload: dict[str, Any]) -> dict[str, Any]:
        company = payload.get("multi_tenant_context", {})
        company_id = company.get("company_id", "unknown_company")
        plan = company.get("subscription_plan", "free").lower()
        features_requested = set(company.get("features_enabled", []))
        enabled_features = self._enabled_features(plan, features_requested)

        job = payload.get("input_format", {}).get("job", {})
        candidates = payload.get("input_format", {}).get("candidates", [])
        scoring_criteria = payload.get("scoring_criteria", {})

        scored_candidates: list[dict[str, Any]] = []
        interview_payload: list[dict[str, Any]] = []
        shortlist_payload: list[dict[str, Any]] = []
        decision_payload: list[dict[str, Any]] = []
        emails: list[dict[str, Any]] = []
        audit_trail: list[dict[str, Any]] = []

        for candidate in candidates:
            candidate_id = candidate.get("candidate_id", "unknown_candidate")
            name = candidate.get("name", "Unknown")
            email = candidate.get("email", "")
            cv_text = candidate.get("cv_text", "")

            parsed = self._parse_cv(cv_text, job, enabled_features)
            component_scores, total_score, uncertainty = self._score_candidate(parsed, job, scoring_criteria, cv_text)
            risk_flags, confidence = self._risk_analysis(parsed, job, cv_text, total_score, uncertainty)
            decision = self._decision(total_score, risk_flags)
            stage = self._pipeline_stage(total_score, decision, payload.get("automation_features", {}))
            tags = self._candidate_tags(parsed, total_score, risk_flags, decision)
            summary = self._summary_text(parsed, component_scores, risk_flags, uncertainty)

            candidate_row = {
                "candidate_id": candidate_id,
                "name": name,
                "email": email,
                "score": round(total_score, 2),
                "stage": stage,
                "confidence_score": confidence,
                "risk_flags": risk_flags,
                "summary": summary,
                "tags": tags,
            }
            scored_candidates.append(candidate_row)

            decision_payload.append(
                {
                    "candidate_id": candidate_id,
                    "decision": decision,
                    "reason": self._decision_reason(decision, total_score, risk_flags),
                }
            )

            if total_score > 75:
                shortlist_payload.append(
                    {
                        "candidate_id": candidate_id,
                        "name": name,
                        "reason": "Strong alignment with role requirements and semantic relevance.",
                    }
                )

            if "ai_interviewer" in enabled_features:
                interview_payload.append(
                    {
                        "candidate_id": candidate_id,
                        "questions": self._generate_interview_questions(job, parsed),
                    }
                )

            if "email_automation" in enabled_features:
                email_type, subject, body = self._email_for_candidate(name, job.get("title", "the role"), decision, stage)
                emails.append(
                    {
                        "candidate_id": candidate_id,
                        "type": email_type,
                        "subject": subject,
                        "body": body,
                    }
                )

            audit_trail.append(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "company_id": company_id,
                    "job_id": job.get("job_id", "unknown_job"),
                    "candidate_id": candidate_id,
                    "actions": [
                        "cv_parsed" if "cv_parsing" in enabled_features else "cv_parsing_skipped",
                        "candidate_scored" if "semantic_scoring" in enabled_features else "default_scoring",
                        f"decision_{decision.lower()}",
                        f"stage_{stage.lower().replace(' ', '_')}",
                    ],
                }
            )

            if "talent_pool" in enabled_features:
                self._store_in_talent_pool(company_id, candidate_id, candidate_row, parsed)

        analytics = self._analytics(scored_candidates) if "analytics" in enabled_features else {
            "top_skills_distribution": [],
            "average_experience": 0,
            "pipeline_conversion_rates": {
                "applied_to_shortlisted": "0%",
                "shortlisted_to_hired": "0%",
            },
        }

        dashboard_summary = {
            "total_candidates": len(scored_candidates),
            "shortlisted": sum(1 for c in scored_candidates if c["stage"] in {"Shortlisted", "Interview", "Hired"}),
            "rejected": sum(1 for c in scored_candidates if c["stage"] == "Rejected"),
            "avg_score": round(mean([c["score"] for c in scored_candidates]), 2) if scored_candidates else 0,
        }

        return {
            "dashboard_summary": dashboard_summary,
            "candidates": scored_candidates,
            "shortlisted_candidates": shortlist_payload,
            "interview_questions": interview_payload,
            "hiring_decisions": decision_payload,
            "email_automation": {
                "send": "email_automation" in enabled_features,
                "emails": emails,
            },
            "analytics": analytics,
            "meta": {
                "company_id": company_id,
                "company_name": company.get("company_name", ""),
                "plan": plan,
                "enabled_features": sorted(enabled_features),
                "feature_restrictions": self._feature_restrictions(plan, features_requested, enabled_features),
                "audit_trail": audit_trail,
            },
        }

    def _enabled_features(self, plan: str, requested: set[str]) -> set[str]:
        allowed = PLAN_FEATURES.get(plan, PLAN_FEATURES["free"])
        return requested & allowed

    def _feature_restrictions(self, plan: str, requested: set[str], enabled: set[str]) -> list[str]:
        restricted = sorted(requested - enabled)
        if not restricted:
            return []
        return [f"Feature '{feature}' is unavailable on plan '{plan}'" for feature in restricted]

    def _parse_cv(self, cv_text: str, job: dict[str, Any], enabled_features: set[str]) -> ParsedCV:
        normalized = cv_text.lower()
        required = [skill.lower() for skill in job.get("required_skills", [])]
        preferred = [skill.lower() for skill in job.get("preferred_skills", [])]

        skills_detected = self._extract_skills(normalized, required + preferred)
        years = self._extract_experience_years(normalized)
        projects = self._extract_lines(normalized, ["project", "built", "developed", "implemented"], max_items=4)
        education = self._extract_lines(normalized, ["bachelor", "master", "phd", "university", "college"], max_items=2)
        tools = self._extract_skills(normalized, ["git", "docker", "kubernetes", "aws", "azure", "gcp", "jira", "linux", "sql"])
        achievements = self._extract_lines(normalized, ["award", "achieved", "increased", "improved", "reduced"], max_items=3)

        if "cv_parsing" not in enabled_features:
            skills_detected = []
            years = None
            projects = []
            education = []
            tools = []
            achievements = []

        return ParsedCV(
            skills=skills_detected,
            experience_years=years,
            projects=projects,
            education=education,
            tools=tools,
            achievements=achievements,
        )

    def _score_candidate(
        self,
        parsed: ParsedCV,
        job: dict[str, Any],
        criteria: dict[str, int],
        cv_text: str,
    ) -> tuple[dict[str, float], float, list[str]]:
        required = [x.lower() for x in job.get("required_skills", [])]
        preferred = [x.lower() for x in job.get("preferred_skills", [])]
        cv_lower = cv_text.lower()

        skills_match = self._ratio_score(parsed.skills, required)
        semantic_match = self._semantic_match_score(
            cv_text=cv_text,
            job_text=f"{job.get('title', '')} {job.get('description', '')}",
            target_skills=required + preferred,
        )

        experience_expected = {
            "junior": 2,
            "mid": 4,
            "senior": 7,
        }.get(job.get("experience_level", "mid"), 4)
        experience_actual = parsed.experience_years or 0
        experience_score = min(100.0, (experience_actual / max(experience_expected, 1)) * 100)

        projects_score = min(100.0, len(parsed.projects) * 25)
        tools_score = self._ratio_score(parsed.tools, ["git", "linux", "sql", "docker"])
        achievements_score = min(100.0, len(parsed.achievements) * 35)
        education_score = 100.0 if parsed.education else 30.0
        communication_score = 75.0 if len(cv_text.split()) > 120 else 45.0
        culture_fit_score = self._culture_fit_score(cv_lower)

        component_scores = {
            "skills_match": skills_match,
            "semantic_match": semantic_match,
            "experience": experience_score,
            "projects": projects_score,
            "tools_stack": tools_score,
            "achievements": achievements_score,
            "education": education_score,
            "communication": communication_score,
            "culture_fit": culture_fit_score,
        }

        weighted_score = 0.0
        criteria_total = sum(criteria.values()) if criteria else 100
        for key, raw in component_scores.items():
            weight = criteria.get(key, 0)
            weighted_score += (raw * weight)

        total = weighted_score / max(criteria_total, 1)

        uncertainty: list[str] = []
        if parsed.experience_years is None:
            uncertainty.append("Experience years missing or unclear")
        if not parsed.projects:
            uncertainty.append("No explicit project evidence found in CV text")
        if not parsed.skills:
            uncertainty.append("Skills evidence is limited")

        return component_scores, max(0.0, min(100.0, total)), uncertainty

    def _semantic_match_score(self, cv_text: str, job_text: str, target_skills: list[str]) -> float:
        if self.semantic_scorer is not None:
            try:
                semantic = self.semantic_scorer.score(job_text=job_text, cv_text=cv_text, target_skills=target_skills)
                return max(0.0, min(100.0, semantic))
            except Exception:
                # Fallback to deterministic lexical matching if embedding inference fails.
                pass

        cv_lower = cv_text.lower()
        if not target_skills:
            return 0.0

        hits = 0
        for skill in target_skills:
            skill_norm = skill.lower()
            synonyms = DEFAULT_SKILL_SYNONYMS.get(skill_norm, {skill_norm})
            if any(alias in cv_lower for alias in synonyms):
                hits += 1

        return (hits / len(target_skills)) * 100

    def _risk_analysis(
        self,
        parsed: ParsedCV,
        job: dict[str, Any],
        cv_text: str,
        score: float,
        uncertainty: list[str],
    ) -> tuple[list[str], int]:
        flags: list[str] = []
        required = [s.lower() for s in job.get("required_skills", [])]
        cv_lower = cv_text.lower()

        missing_required = [skill for skill in required if skill not in parsed.skills and skill not in cv_lower]
        if missing_required:
            flags.append("skill_gap")

        if (parsed.experience_years or 0) <= 1:
            flags.append("low_experience")

        if len(cv_text.split()) < 90:
            flags.append("generic_cv")

        if (parsed.experience_years or 0) >= 12 and job.get("experience_level") in {"junior", "mid"}:
            flags.append("overqualified")

        company_like_mentions = len(re.findall(r"\b(at|company|inc|llc|ltd|corp)\b", cv_lower))
        if company_like_mentions >= 8 and (parsed.experience_years or 0) <= 5:
            flags.append("job_hopping")

        confidence = 90
        confidence -= min(30, len(uncertainty) * 12)
        confidence -= min(20, len(flags) * 4)
        if score < 50:
            confidence -= 10

        return sorted(set(flags)), max(0, min(100, confidence))

    def _decision(self, score: float, risk_flags: list[str]) -> str:
        major_risk = "skill_gap" in risk_flags and "low_experience" in risk_flags
        if score > 80 and not major_risk:
            return "Hire"
        if score < 60 or major_risk:
            return "Reject"
        return "Consider"

    def _pipeline_stage(self, score: float, decision: str, automation: dict[str, Any]) -> str:
        auto_stage = bool(automation.get("auto_stage_movement", True))
        if not auto_stage:
            return "Applied"

        if score < 50:
            return "Rejected"
        if decision == "Hire":
            return "Hired"
        if score > 75:
            return "Shortlisted"
        if score >= 60:
            return "Screening"
        return "Rejected"

    def _candidate_tags(self, parsed: ParsedCV, score: float, risk_flags: list[str], decision: str) -> list[str]:
        tags = [f"decision:{decision.lower()}", f"score_band:{self._score_band(score)}"]
        for skill in parsed.skills:
            tags.append(f"skill:{skill}")
        for risk in risk_flags:
            tags.append(f"risk:{risk}")
        return tags

    def _summary_text(
        self,
        parsed: ParsedCV,
        component_scores: dict[str, float],
        risk_flags: list[str],
        uncertainty: list[str],
    ) -> str:
        strongest = sorted(component_scores.items(), key=lambda x: x[1], reverse=True)[:2]
        strengths = ", ".join(f"{k} ({v:.0f})" for k, v in strongest)
        risks = ", ".join(risk_flags) if risk_flags else "none"
        uncertainty_text = "; ".join(uncertainty) if uncertainty else "No major uncertainty detected"

        experience_text = (
            f"{parsed.experience_years:.1f} years"
            if parsed.experience_years is not None
            else "experience not clearly stated"
        )
        return (
            f"Candidate shows {experience_text}; strongest dimensions: {strengths}. "
            f"Risk flags: {risks}. Uncertainty: {uncertainty_text}."
        )

    def _generate_interview_questions(self, job: dict[str, Any], parsed: ParsedCV) -> list[dict[str, str]]:
        topics = parsed.skills[:4] or [s.lower() for s in job.get("required_skills", [])[:4]]
        if not topics:
            topics = ["software engineering"]

        questions: list[dict[str, str]] = []
        idx = 0
        while len(questions) < 8:
            topic = topics[idx % len(topics)]
            if len(questions) < 4:
                q = INTERVIEW_QUESTION_TEMPLATES["technical"][idx % len(INTERVIEW_QUESTION_TEMPLATES["technical"])].format(topic=topic)
                questions.append(
                    {
                        "type": "technical",
                        "question": q,
                        "expected_signal": "Demonstrates hands-on depth, architecture reasoning, and measurable outcomes.",
                    }
                )
            elif len(questions) < 6:
                q = INTERVIEW_QUESTION_TEMPLATES["behavioral"][idx % len(INTERVIEW_QUESTION_TEMPLATES["behavioral"])]
                questions.append(
                    {
                        "type": "behavioral",
                        "question": q,
                        "expected_signal": "Shows ownership, collaboration, and communication clarity.",
                    }
                )
            else:
                q = INTERVIEW_QUESTION_TEMPLATES["scenario"][idx % len(INTERVIEW_QUESTION_TEMPLATES["scenario"])]
                questions.append(
                    {
                        "type": "behavioral",
                        "question": q,
                        "expected_signal": "Structured thinking under constraints and practical prioritization.",
                    }
                )
            idx += 1

        return questions

    def _email_for_candidate(self, name: str, title: str, decision: str, stage: str) -> tuple[str, str, str]:
        if decision == "Hire":
            return (
                "offer",
                f"Offer Update - {title}",
                f"Hi {name}, we are pleased to move forward with an offer discussion for the {title} role.",
            )

        if stage in {"Shortlisted", "Interview"} or decision == "Consider":
            return (
                "interview_invite",
                f"Interview Invitation - {title}",
                f"Hi {name}, thank you for applying. We would like to schedule an interview for the {title} role.",
            )

        return (
            "rejection",
            f"Application Update - {title}",
            f"Hi {name}, thank you for your application. We will not be moving forward at this stage.",
        )

    def _analytics(self, candidates: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(candidates)
        if total == 0:
            return {
                "top_skills_distribution": [],
                "average_experience": 0,
                "pipeline_conversion_rates": {
                    "applied_to_shortlisted": "0%",
                    "shortlisted_to_hired": "0%",
                },
            }

        skill_counter = Counter()
        experiences: list[float] = []

        for candidate in candidates:
            for tag in candidate.get("tags", []):
                if tag.startswith("skill:"):
                    skill_counter[tag.replace("skill:", "")] += 1

            exp = self._extract_numeric_experience_from_summary(candidate.get("summary", ""))
            if exp is not None:
                experiences.append(exp)

        shortlisted = sum(1 for c in candidates if c.get("stage") in {"Shortlisted", "Interview", "Hired"})
        hired = sum(1 for c in candidates if c.get("stage") == "Hired")

        applied_to_shortlisted = (shortlisted / total) * 100
        shortlisted_to_hired = (hired / shortlisted) * 100 if shortlisted else 0.0

        return {
            "top_skills_distribution": [f"{skill}:{count}" for skill, count in skill_counter.most_common(8)],
            "average_experience": round(mean(experiences), 2) if experiences else 0,
            "pipeline_conversion_rates": {
                "applied_to_shortlisted": f"{applied_to_shortlisted:.2f}%",
                "shortlisted_to_hired": f"{shortlisted_to_hired:.2f}%",
            },
        }

    def _store_in_talent_pool(
        self,
        company_id: str,
        candidate_id: str,
        candidate_row: dict[str, Any],
        parsed: ParsedCV,
    ) -> None:
        if company_id not in self.talent_pool:
            self.talent_pool[company_id] = {}

        self.talent_pool[company_id][candidate_id] = {
            "candidate": candidate_row,
            "skills": parsed.skills,
            "tools": parsed.tools,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    def talent_pool_recommendations(self, company_id: str, required_skills: list[str], limit: int = 5) -> list[dict[str, Any]]:
        company_pool = self.talent_pool.get(company_id, {})
        if not company_pool:
            return []

        ranked: list[tuple[float, dict[str, Any]]] = []
        for row in company_pool.values():
            cand = row["candidate"]
            skill_tags = [tag.replace("skill:", "") for tag in cand.get("tags", []) if tag.startswith("skill:")]
            score = self._ratio_score(skill_tags, [s.lower() for s in required_skills])
            ranked.append((score, cand))

        ranked.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in ranked[:limit]]

    def _extract_skills(self, text: str, target_skills: list[str]) -> list[str]:
        found = []
        for skill in target_skills:
            s = skill.lower().strip()
            if not s:
                continue
            aliases = DEFAULT_SKILL_SYNONYMS.get(s, {s})
            if any(alias in text for alias in aliases):
                found.append(s)
        return sorted(set(found))

    def _extract_experience_years(self, text: str) -> float | None:
        patterns = [
            r"(\d+(?:\.\d+)?)\+?\s*years?",
            r"experience\s*[:\-]\s*(\d+(?:\.\d+)?)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return float(match.group(1))
        return None

    def _extract_lines(self, text: str, keywords: list[str], max_items: int) -> list[str]:
        lines = [ln.strip() for ln in re.split(r"[\n\r\.]", text) if ln.strip()]
        hits: list[str] = []
        for line in lines:
            if any(keyword in line for keyword in keywords):
                hits.append(line[:200])
            if len(hits) >= max_items:
                break
        return hits

    def _ratio_score(self, observed: list[str], expected: list[str]) -> float:
        expected_norm = [e.lower() for e in expected if e]
        if not expected_norm:
            return 0.0
        observed_set = {o.lower() for o in observed}
        matched = sum(1 for item in expected_norm if item in observed_set)
        return (matched / len(expected_norm)) * 100

    def _culture_fit_score(self, cv_lower: str) -> float:
        markers = ["collaboration", "ownership", "impact", "customer", "mentor", "team"]
        score = sum(1 for marker in markers if marker in cv_lower) * 16
        return min(100.0, score)

    def _score_band(self, score: float) -> str:
        if score >= 80:
            return "high"
        if score >= 60:
            return "medium"
        return "low"

    def _decision_reason(self, decision: str, score: float, risk_flags: list[str]) -> str:
        if decision == "Hire":
            return f"Score {score:.1f} with manageable risk profile ({', '.join(risk_flags) if risk_flags else 'no critical flags'})."
        if decision == "Consider":
            return f"Score {score:.1f}; candidate has potential but needs deeper interview validation."
        return f"Score {score:.1f} and/or material risk flags ({', '.join(risk_flags) if risk_flags else 'n/a'})."

    def _extract_numeric_experience_from_summary(self, summary: str) -> float | None:
        m = re.search(r"(\d+(?:\.\d+)?) years", summary)
        if not m:
            return None
        value = float(m.group(1))
        if math.isnan(value):
            return None
        return value
