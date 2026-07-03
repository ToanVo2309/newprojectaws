# AI Resume Matching & Interview Preparation Platform

Local-first MVP for analyzing how well a CV matches a Job Description. The app calculates matching score, matched and missing skills, CV quality signals, improvement suggestions, and interview questions.

## Tech Stack

- Backend: FastAPI, SQLAlchemy, Alembic, JWT auth
- Worker: Celery background worker with Redis broker
- Database: PostgreSQL
- Storage: Local uploads, with room to replace by S3/MinIO
- AI: Mock provider by default, optional Ollama provider
- Frontend: React, Vite, TypeScript
- Proxy: Nginx
- Local runtime: Docker Compose

## Folder Structure

```text
Resume-Matching-AWS/
├── backend/              # Source Backend
├── worker/               # Source Worker
├── frontend/             # Source Frontend
├── docs/                 # Documents
│   ├── API_SPEC.md
│   ├── AWS_MIGRATION_PLAN.md
│   └── screenshots/
├── README.md             # Project introduction
├── .gitignore
├── .env.example
├── LICENSE
└── docker-compose.yml
```

## Run Locally

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Frontend: http://localhost:8080
- Swagger API Docs: http://localhost:8080/docs
- Health: http://localhost:8080/api/health
- Ready: http://localhost:8080/api/ready

## Use Real AI Feedback

By default the project uses `AI_PROVIDER=mock`, which returns rule-based demo feedback. To generate real CV/JD feedback through an AI API, update `.env`:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-1.5-flash
```

Then rebuild the services:

```bash
docker compose down
docker compose up --build
```

The worker sends the extracted CV text, extracted JD text, and matching metrics to the AI provider. The API response is used for summary, strengths, weaknesses, risk flags, recruiter recommendations, candidate improvement suggestions, and interview questions.

## Quick Test Flow

1. Register or login.
2. Create a job.
3. Upload CV PDF/DOCX.
4. Upload JD PDF/DOCX.
5. Enqueue the job.
6. Wait until status is `completed`.
7. Open the result report.

## Useful Commands

```bash
# Start all services
docker compose up --build

# Backend logs
docker compose logs -f backend

# Worker logs
docker compose logs -f worker

# Reset local database volumes
docker compose down -v

# Run migrations manually
docker compose exec backend alembic upgrade head

# Create local admin user
docker compose exec backend python -m app.scripts.create_admin
```

## Main API Groups

Auth:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/refresh-token`
- `POST /api/auth/logout`
- `GET /api/me`

Uploads:

- `POST /api/uploads`
- `GET /api/uploads/{file_id}`
- `DELETE /api/uploads/{file_id}`

Jobs:

- `POST /api/jobs`
- `GET /api/jobs`
- `GET /api/jobs/{job_id}`
- `POST /api/jobs/{job_id}/enqueue`
- `GET /api/jobs/{job_id}/result`
- `DELETE /api/jobs/{job_id}`

Admin:

- `GET /api/admin/jobs`
- `GET /api/admin/jobs/{job_id}/events`
- `GET /api/admin/users`

## AWS Migration Later

Keep the local MVP stable first. Later migration targets are RDS PostgreSQL, S3, SQS or managed Redis, ECS/EC2, CloudFront, ALB, Secrets Manager, and CloudWatch. See `docs/AWS_MIGRATION_PLAN.md`.
