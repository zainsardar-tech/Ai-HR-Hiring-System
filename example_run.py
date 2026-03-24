import json

from ats_engine import MultiTenantATS


if __name__ == "__main__":
    payload = {
        "system_role": "You are a SaaS-grade AI HR platform assistant.",
        "multi_tenant_context": {
            "company_id": "comp_123",
            "company_name": "Acme Robotics",
            "subscription_plan": "enterprise",
            "company_context": "Mission-driven automation company with strong ownership culture",
            "features_enabled": [
                "cv_parsing",
                "semantic_scoring",
                "ai_interviewer",
                "email_automation",
                "analytics",
                "talent_pool",
                "pipeline_tracking",
            ],
        },
        "input_format": {
            "job": {
                "job_id": "job_001",
                "title": "Senior Python Backend Engineer",
                "description": "Build scalable backend APIs for AI systems",
                "required_skills": ["python", "sql", "aws", "docker"],
                "preferred_skills": ["machine learning", "kubernetes"],
                "experience_level": "senior",
            },
            "candidates": [
                {
                    "candidate_id": "cand_001",
                    "name": "Aisha Khan",
                    "email": "aisha@example.com",
                    "cv_text": "Senior backend engineer with 8 years experience. Built Python and FastAPI services on AWS, improved API latency by 30 percent, designed Docker-based deployments, led team collaboration, and delivered ML inference pipelines. Bachelor in Computer Science.",
                    "source": "LinkedIn",
                },
                {
                    "candidate_id": "cand_002",
                    "name": "Rohan Mehta",
                    "email": "rohan@example.com",
                    "cv_text": "Software developer with 1 year experience. Worked on frontend and basic scripts. Familiar with JavaScript and Git.",
                    "source": "Website",
                },
            ],
        },
        "scoring_criteria": {
            "skills_match": 25,
            "semantic_match": 20,
            "experience": 15,
            "projects": 10,
            "tools_stack": 10,
            "achievements": 5,
            "education": 5,
            "communication": 5,
            "culture_fit": 5,
        },
        "automation_features": {
            "auto_shortlisting": "score > 75",
            "auto_rejection": "score < 50",
            "auto_stage_movement": True,
        },
    }

    engine = MultiTenantATS()
    output = engine.process(payload)
    print(json.dumps(output, indent=2))
