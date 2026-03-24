import pytest
from schemas import CompanyCreate, JobCreate, CandidateCreate, ScoreRunRequest

def test_create_company(client):
    payload = {
        "company_id": "test_corp",
        "company_name": "Test Corporation",
        "subscription_plan": "enterprise",
        "features_enabled": ["cv_parsing", "analytics"]
    }
    response = client.post("/companies", json=payload)
    assert response.status_code == 200
    assert response.json()["id"] == "test_corp"
    assert response.json()["name"] == "Test Corporation"

def test_create_job(client):
    # Setup company
    client.post("/companies", json={
        "company_id": "c1", 
        "company_name": "C1",
        "features_enabled": ["cv_parsing"]
    })
    
    payload = {
        "job_id": "j1",
        "title": "Python Dev",
        "description": "Backend role",
        "required_skills": ["python", "fastapi"],
        "experience_level": "senior"
    }
    response = client.post("/companies/c1/jobs", json=payload, headers={"X-Company-Id": "c1"})
    assert response.status_code == 200
    assert response.json()["job_id"] == "j1"

def test_tenant_mismatch(client):
    # Setup company
    client.post("/companies", json={
        "company_id": "c1", 
        "company_name": "C1",
        "features_enabled": ["cv_parsing"]
    })
    
    payload = {
        "job_id": "j1",
        "title": "Python Dev",
        "description": "Backend role",
        "required_skills": ["python", "fastapi"],
        "experience_level": "senior"
    }
    # Mismatch header
    response = client.post("/companies/c1/jobs", json=payload, headers={"X-Company-Id": "c2"})
    assert response.status_code == 403
    assert response.json()["detail"] == "Tenant mismatch"

def test_candidate_creation_and_scoring(client):
    # 1. Setup Company
    client.post("/companies", json={
        "company_id": "acme", 
        "company_name": "Acme",
        "features_enabled": ["cv_parsing", "semantic_scoring"]
    })
    
    # 2. Setup Job
    client.post("/companies/acme/jobs", 
                json={"job_id": "py_job", "title": "Dev", "description": "Dev", "required_skills": ["python"], "experience_level": "senior"},
                headers={"X-Company-Id": "acme"})
    
    # 3. Create Candidate
    cand_payload = {
        "candidate_id": "can_01",
        "name": "Zain Sardar",
        "email": "zain@test.com",
        "source": "LinkedIn",
        "cv_text": "Senior Python Developer with 5 years experience."
    }
    client.post("/companies/acme/candidates", json=cand_payload, headers={"X-Company-Id": "acme"})
    
    # 4. Run Scoring
    score_payload = {
        "candidate_ids": ["can_01"],
        "scoring_criteria": {"skills_match": 100},
        "automation_features": {"auto_stage_movement": True}
    }
    response = client.post("/companies/acme/jobs/py_job/score", json=score_payload, headers={"X-Company-Id": "acme"})
    
    assert response.status_code == 200
    data = response.json()
    assert "candidates" in data
    assert len(data["candidates"]) > 0
    assert data["candidates"][0]["candidate_id"] == "can_01"
    assert data["candidates"][0]["score"] > 0
