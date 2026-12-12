# GymFlow

Gym management SaaS for small-city gyms in India: members, memberships, QR attendance, payments with UPI links, WhatsApp renewal reminders, a calorie tracker and a strength tracker, in English and Hindi. One deployment serves many gyms; each gym sees only its own data.

- **Backend:** FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, PostgreSQL 16 (SQLite for local dev and tests)
- **Frontend:** Next.js 16, React 18, TypeScript, Tailwind, installable as a PWA
- **Ops:** multi-stage non-root Docker images, Docker Compose, GitHub Actions (ruff, pytest, Postgres migration check, lint, typecheck, build, Trivy)

How it fits together: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Decisions: [docs/adr](docs/adr).

## Run it locally (no Docker)

Needs Python 3.11+ and Node 20+.

**Backend**, Windows (PowerShell):

```powershell
cd Backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.seed
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

**Backend**, Linux/macOS:

```bash
cd Backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs. Using `python -m pip` (not `pip.exe`) also works where Windows Application Control blocks venv executables.

**Frontend** (same on every OS):

```bash
cd Frontend
npm ci
npm run dev
```

App: http://localhost:3000.

### Demo logins (local only)

`python -m app.seed` creates them when `SEED_DEMO=true` (the default when `APP_ENV=dev`). The password is `DEMO_PASSWORD` (default `password123`). Never enable the demo seed where real data lives.

| Email | Role |
|---|---|
| owner@gymflow.example.com | gym owner |
| reception@gymflow.example.com | receptionist |
| trainer@gymflow.example.com | trainer |
| member@gymflow.example.com | member (Neha: has food logs and 6 weeks of training) |
| admin@gymflow.example.com | platform super admin |

## Run with Docker

```bash
cp .env.example .env        # Windows: copy .env.example .env
# fill POSTGRES_PASSWORD and JWT_SECRET_KEY in .env
docker compose up --build
```

Compose starts, in order: `postgres`, `migrate` (runs `alembic upgrade head` and the seed once, then exits), then `backend`, `scheduler` and `frontend`. Only `migrate` touches the schema, so you can run several backend containers. Use `localhost` (not `127.0.0.1`) for both the app and the API in the browser, so the session cookie is sent.

Set `PLATFORM_UPI_ID` in `.env` to show gyms a UPI link for paying their GymFlow plan.

## Daily job

`python -m app.jobs.daily` does four things in each gym's timezone:

- marks lapsed memberships expired;
- queues renewal reminders 7, 3 and 1 days before expiry;
- moves gyms whose paid plan has ended back to Starter;
- clears failed-login rows older than a day.

It is safe to run any number of times. With Docker, the `scheduler` service runs it every hour (`JOB_INTERVAL_MINUTES`). Without Docker, run `python -m app.jobs.scheduler`, or schedule `python -m app.jobs.daily` with cron or Windows Task Scheduler. `docker compose run --rm jobs` runs it once.

## Tests and checks

```bash
cd Backend && python -m pytest -q && python -m ruff check .
cd Frontend && npm run lint && npm run typecheck && npm run build
```

The test database is built from the Alembic migrations, and `tests/test_migrations.py` fails if a model changes without a migration. Tests run on SQLite by default. To run them on PostgreSQL, as CI does, set `TEST_DATABASE_URL`; this wipes that database:

```bash
TEST_DATABASE_URL=postgresql+psycopg2://gymflow:<password>@localhost:5432/gymflow_test python -m pytest -q
``` Every change to the schema goes through Alembic:

```bash
python -m alembic revision --autogenerate -m "describe the change"
python -m alembic upgrade head
```

## Project map

| Path | What it holds |
|---|---|
| `Backend/app/api` | Routes, plus `deps.py`: auth, roles and the gym scope every tenant route uses |
| `Backend/app/services` | Business logic: attendance, members and their logins, billing (invoices, dues), audit, dashboard, nutrition, strength, messaging |
| `Backend/app/repositories` | Database queries, every one filtered by `gym_id` |
| `Backend/app/jobs` | The daily job and the hourly scheduler that runs it |
| `Backend/alembic` | Migrations, the only owner of the schema |
| `Backend/tests` | API, tenant isolation, nutrition, strength, jobs, migration drift |
| `Frontend/app` | Pages: one folder per screen |
| `Frontend/lib` | API client (cookie session, refresh), session, English/Hindi dictionary |
| `.github/workflows/ci.yml` | CI pipeline |
