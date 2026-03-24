# 🚀 Ai HR Hiring System - Advanced ATS Engine

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Modern-green.svg)](https://fastapi.tiangolo.com/)
[![AI](https://img.shields.io/badge/AI-Semantic--Scoring-indigo.svg)](https://huggingface.co/sentence-transformers)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/Tests-Pytest--Passed-brightgreen.svg)](https://docs.pytest.org/en/8.0.x/)

An enterprise-grade, **Multi-Tenant Applicant Tracking System (ATS)** powered by AI Semantic Search. This system revolutionizes HR by automatically parsing, scoring, and ranking candidates based on context, not just keywords.

---

## ✨ Key Features

*   **🧠 Semantic AI Scoring:** Uses `SentenceTransformers` to understand the context of resumes and job descriptions for precise matching.
*   **🏢 Multi-Tenant Architecture:** Secure data isolation between different companies using a mandatory `X-Company-Id` tenant guard.
*   **🚩 Intelligent Risk Analysis:** Detects "Generic CVs", "Skill Gaps", and "Low Experience" (<= 1 year) automatically.
*   **🎤 AI Interview Generator:** Auto-generates technical and behavioral questions tailored specifically to the candidate's profile.
*   **📊 Dynamic Analytics:** Real-time dashboards for pipeline conversion rates, average experience, and skill distribution.
*   **🧪 Robust Testing:** 100% core logic coverage with automated Pytest suites.
*   **🐳 Containerized:** Ready for instant deployment via Docker and Gunicorn.

---

## 📂 Project Structure

```text
.
├── app.py                # FastAPI REST Controllers
├── service.py            # Business Logic Layer
├── ats_engine.py         # AI Scoring & Parsing Engine
├── models.py             # SQLAlchemy Database Models
├── schemas.py            # Pydantic Data Validation
├── semantic_scorer.py    # AI Embedding Logic
├── database.py           # DB Connection & Session Management
├── tests/                # Automated Test Suite (Pytest)
├── Dockerfile            # Container Configuration
└── README.md             # This Document
```

---

## 🚀 Quick Start (Docker)

Get the system up and running in seconds:

```bash
docker build -t ai-hr-ats .
docker run -p 8000:8000 ai-hr-ats
```
Visit **`http://localhost:8000/docs`** to explore the interactive API.

---

## 🛠️ Manual Installation & Testing

1.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
2.  **Run Tests:**
    ```bash
    pytest
    ```
3.  **Run Development Server:**
    ```bash
    uvicorn app:app --reload
    ```

---

## 📖 Documentation
*   [**API Reference**](API_DOCS.md) - Deep dive into endpoints and JSON schemas.
*   [**Installation Guide**](INSTALL.md) - Detailed local and production setup steps.

---
*Developed for modern HR teams who want to leverage AI for better hiring decisions.*
