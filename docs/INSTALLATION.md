# Local Installation Guide

## Prerequisites
- **Docker & Docker Compose** (recommended for single-command startup), OR:
- **Python 3.12+** and **Node.js 20+** for local development without containers.

## Option A: Single-Command Docker Compose

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Start both services:
   ```bash
   docker compose up --build
   ```
3. Access the application at `http://localhost` (backend API health at `http://localhost:8000/health`).
   - With `MODERATION_MOCK=true` and empty AWS credentials in `.env`, the backend runs an embedded `moto` AWS mock automatically, creates the S3 bucket and 4 DynamoDB tables, and seeds `admin@example.com` / `AdminPass123!`.

## Option B: Local Development (Python + Vite)

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests & linter:
```bash
ruff check app tests
pytest --cov=app --cov-report=term-missing
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Run frontend tests & production build:
```bash
npm test
npm run build
```

## Mock Moderation Filename Triggers
When `MODERATION_MOCK=true`, filename keywords deterministically exercise every branch:
- `explicit` / `unsafe` / `reject` / `nsfw` / `violence` → **Rejected** (`95.4%`)
- `pending` / `review` / `manual` / `suggestive` / `borderline` → **Manual Review** (`78.2%`)
- `error` / `unavailable` / `throttle` → **Fail-safe Manual Review** (`"moderation service unavailable"`)
- Any other filename → **Approved**
