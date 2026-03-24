# 📄 API Reference - Ai HR Hiring System

The AI HR Hiring System backend exposes a RESTful API built on **FastAPI**. It handles complex JSON responses with AI-generated feedback, scores, and analytics.

---

## Important Concept: Multi-Tenancy Header
Because this is a multi-tenant platform, **virtually every request relating to jobs, candidates, scoring, or analytics** must include the following HTTP Header:
`X-Company-Id: <your_company_id>`

Failing to include this or sending a mismatched `x-company-id` array will result in a **403 Forbidden - Tenant Mismatch** error.

---

## 🚀 Key Endpoints

### 1. Register a Company (Tenant)
**POST** `/companies`
**Body:**
```json
{
  "company_id": "c1",
  "company_name": "Tech Innovators",
  "subscription_plan": "enterprise",
  "features_enabled": ["cv_parsing", "semantic_scoring"]
}
```
**Notes:** Before you can do anything else, a company MUST exist. The `company_id` serves as your multi-tenant isolation key.

### 2. Add a Job
**POST** `/companies/{company_id}/jobs`
**Headers:** `X-Company-Id: c1`
**Body:**
```json
{
  "job_id": "job_01",
  "title": "Senior Python Backend Engineer",
  "description": "Looking for scalable API builders.",
  "required_skills": ["python", "sql", "aws", "fastapi"],
  "experience_level": "senior"
}
```

### 3. Add a Candidate
**POST** `/companies/{company_id}/candidates`
**Headers:** `X-Company-Id: c1`
**Body:**
```json
{
  "candidate_id": "cand_01",
  "name": "Jane Doe",
  "email": "jane@example.com",
  "source": "LinkedIn",
  "cv_text": "I am a Senior Backend Engineer with 8 years of experience. Built scalable Python APIs on AWS."
}
```
**Notes:** You can post raw text obtained from parsing PDF/Word files in your preferred upload middleware into the `cv_text` field.

### 4. Trigger AI Scoring
**POST** `/companies/{company_id}/jobs/{job_id}/score`
**Headers:** `X-Company-Id: c1`
**Body:**
```json
{
  "candidate_ids": ["cand_01"],
  "scoring_criteria": {
    "skills_match": 40,
    "experience": 30,
    "communication": 30
  },
  "automation_features": {
    "auto_stage_movement": true
  }
}
```
**Response Understanding:**
- `score`: Candidates receive an overall unified rating `0 - 100`.
- `risk_flags`: If the experience is too low or skills are critically missing, it appears here (`low_experience`, `skill_gap`).
- `decision`: "Hire", "Consider", or "Reject".
- `interview_questions`: The semantic engine provides 8 auto-generated questions explicitly meant to grill the missing links in the candidate's cv.

### 5. Fetch Company Analytics
**GET** `/companies/{company_id}/analytics`
**Headers:** `X-Company-Id: c1`
**Overview:** Returns JSON analytics regarding the conversion rates (`Applied -> Shortlisted -> Hired`), the `average_experience` across all tracked candidates, and the most common tech stack detected across applicants. Use this mapped JSON directly into a frontend charting library like Recharts or Chart.js!
