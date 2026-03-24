# 📒 Installation Guide - Ai HR Hiring System

This document covers how to install, test, and run the **AI HR Hiring System** API from local development up to production deployment.

## 🛠️ Local Development Setup (Backend)

### 1. Clone & Environment
```bash
git clone <your_repo_url>
cd "Ai HR Hiring System"

# Create a virtual environment
python -m venv .venv

# Activate it
source .venv/bin/activate  # On Linux/macOS
# OR
.venv\Scripts\activate     # On Windows
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Environment Variables
To get the backend running locally, copy the `.env.example` file to create a live `.env`:
```bash
cp .env.example .env
```
Ensure your `DATABASE_URL` is configured correctly:
- Use `sqlite:///./ai_hr_hiring.db` for fast local testing.
- Use `postgresql+psycopg://username:password@localhost/dbname` for relational integrity.

### 4. Run the Dev Server
```bash
uvicorn app:app --reload
```
You can now access the interactive dashboard at **`http://127.0.0.1:8000/docs`**.

---

## 🏭 Production Deployment

For production, you should never use `uvicorn --reload` or SQLite. Follow these best practices:

### 1. Database
Shift completely from SQLite to **PostgreSQL**. Update your `.env` deployed config to point to an AWS RDS or managed database.

### 2. Production ASGI Server (Gunicorn)
```bash
pip install gunicorn

# Run with 4 concurrent worker processes
gunicorn app:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```
