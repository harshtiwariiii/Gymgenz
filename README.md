# GymFlow

Gym management SaaS for small-city gyms in India: members, memberships (renew, freeze, cancel), QR attendance, payments with UPI links, voids and refunds, GST invoices, WhatsApp reminders for renewals, dues and missing members, a joining form behind a QR poster, UPI payments sent from the member app, staff attendance, import from Excel, a calorie tracker, and a strength and body tracker (type a workout as plain text, records and next targets for every exercise, weekly sets per muscle, a training calendar, body weight and tape trends against a goal), a self-service account page (optional photo, signed-in devices, own details and training profile), member photos the front desk can add and check-in shows, in English and Hindi. One deployment serves many gyms; each gym sees only its own data. The same Next.js app serves the public website (landing, gym sign-up, demo requests, privacy, terms, account deletion; pricing is closed during the pilot), in the "Night gym" look (black, plate red, ember orange).

- **Backend:** FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, PostgreSQL 16 (SQLite for local dev and tests)
- **Frontend:** Next.js 16, React 18, TypeScript, Tailwind, installable as a PWA
- **Ops:** multi-stage non-root Docker images, Docker Compose, GitHub Actions (ruff, pytest, Postgres migration check, lint, typecheck, build, Trivy)

How it fits together: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Decisions: [docs/adr](docs/adr). Going live: [docs/LAUNCH.md](docs/LAUNCH.md). Phone apps: [docs/MOBILE.md](docs/MOBILE.md).

## Run it locally (no Docker)

Needs Python 3.11+ and Node 24.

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

Website: http://localhost:3000. App sign-in: http://localhost:3000/login. Create a gym: http://localhost:3000/signup.

### Demo logins (local only)

`python -m app.seed` creates them when `SEED_DEMO=true` (the default when `APP_ENV` is `dev` or `test`). The password is `DEMO_PASSWORD` (default `password123`). Outside dev and test the API and the seed refuse to run with `SEED_DEMO=true`, so these logins can't reach a real deployment.

| Email | Role |
|---|---|
| owner@gymflow.example.com | gym owner |
| reception@gymflow.example.com | receptionist |
| trainer@gymflow.example.com | trainer |
| member@gymflow.example.com | member (Neha: food logs, 6 weeks of training, 8 weeks of weigh-ins and a weight goal) |
| admin@gymflow.example.com | platform super admin |

### Track your own training

Open **Strength** (members see their own; staff pick a member first). The **Log** tab takes plain text, one line per exercise, and shows what it understood before you save:

```
bench 60x8x3        # 3 sets of 8 at 60 kg
squat 100 5x5
row 50x10,10,8      # one set per number
pullup +10x8        # bodyweight moves: + is added weight, 3x8 is sets x reps
bw 72.5             # body weight; waist 81, arm 34 for the tape
yesterday           # lines after this go on that day (also mon, 12/12, 2026-12-10)
```

Ctrl+Enter saves. "Repeat last workout" fills in your last session. **Progress** shows strength per exercise over 4 weeks to all time and hard sets per muscle against 10 to 20 a week; **Records** has your bests, strength level on the big lifts, next targets, plateaus and the training calendar; **Body** has the weight trend with a 7-day average, pace for your goal, measurements and protein per kg. To use it yourself as a gym owner, trainer or receptionist, open **My account → My own training** and choose **Start fresh** (or link the member record you already made for yourself). Strength and Calories then open on your own record. How it works: [ADR 0009](docs/adr/0009-personal-training-insights.md).

### My account

Every login can add a photo (optional; it is re-drawn as a square image, so phone location data never gets stored), change their language (saved to the login), see every signed-in phone and computer and sign any of them out, and change the password. People who train also edit their own phone number, address, emergency contact and WhatsApp consent, and fill in an optional training profile: height, birth year, sex, experience and training days a week. That profile gives suggested daily calories and protein, strength levels on Records, and a streak measured against their own weekly target. Workouts and weigh-ins download as CSV for Excel or Google Sheets. Details: [ADR 0010](docs/adr/0010-my-account-photos-devices-train-here.md).

The front desk (owner or receptionist) can also add a member's photo from Members (open the member, then Photo), with the member's OK, including members without a login. It is one photo per member: the member sees the same one on My account and can change or remove it there. Check-in shows it next to the membership status, and the attendance list shows it on every visit, so the desk can match the face to the QR card. Staff add their own photo on My account. Details: [ADR 0011](docs/adr/0011-member-photos-from-the-front-desk.md).

### At the front desk

- **Dashboard:** who to talk to today and why (plan ended or ending, money due, stopped coming), joining forms and UPI payments that wait, and who is on duty.
- **Joining forms:** the owner switches the form on and prints its QR poster. A new person fills it in on their own phone, and can choose their own email and password. The desk accepts it, picks the plan and takes the money in one step.
- **Attendance:** scan with the phone's camera, a USB scanner, or find the person by name. The camera needs `https` (or `localhost`).
- **Members → a name:** plan, bills, payments, visits, details, photo, app login and QR card on one page. A mobile number is found however it was typed, and a number already in use gets a warning. **Bring from Excel** adds many members at once and shows every row before it saves.
- **Payments:** the day's money by cash, UPI, card and bank to count the cash box against, unpaid bills, a UPI QR for the exact amount, receipts ready for WhatsApp, and the payments members sent from their app. Look for the reference in the gym's bank or UPI app before you confirm one.
- **Staff attendance:** receptionists and trainers clock in and out; the owner sees days and hours for each month and can correct them.
- **Memberships:** the owner adds plans, changes names and prices, and switches plans off. **Reports:** money by month and by payment method, and which plans sell. **Payments (Excel)** is the file for the accountant; **Members (Excel)** can be read back in by Bring from Excel.
- **Without internet:** a member who has opened the app once still gets their QR card at the door.

`APP_BASE_URL` must be the public address of the site, because the joining poster and its QR code point to it. Details: [ADR 0012](docs/adr/0012-front-desk-tools.md).

## Run with Docker

```bash
cp .env.example .env        # Windows: copy .env.example .env
# fill POSTGRES_PASSWORD and JWT_SECRET_KEY in .env
docker compose up --build
```

Compose starts, in order: `postgres`, `migrate` (runs `alembic upgrade head` and the seed once, then exits), then `backend`, `scheduler` and `frontend`. Only `migrate` touches the schema, so you can run several backend containers. Use `localhost` (not `127.0.0.1`) for both the app and the API in the browser, so the session cookie is sent.

Set `PLATFORM_UPI_ID` in `.env` to show gyms a UPI link for paying their GymFlow plan.

### First admin, email and backups

- **First super admin** on a real deployment: set `BOOTSTRAP_ADMIN_EMAIL` and a 12+ character `BOOTSTRAP_ADMIN_PASSWORD` for the first start (used only while no admin exists), or run `docker compose run --rm backend python -m app.cli create-admin you@example.com`. `python -m app.cli reset-password <email>` resets any login. Both read the password from `NEW_PASSWORD` or ask for it.
- **Password-reset email** needs `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` and `APP_BASE_URL` (the site the link opens). Without SMTP, requests are accepted and a warning is logged.
- **Backups:** the `backup` service runs `pg_dump` daily into `./backups` and keeps `BACKUP_KEEP_DAYS` (14). Copy that folder off the server. Restore with `scripts/restore.sh backups/<file>.dump`.
- **App icons:** `python scripts/make_icons.py` redraws the PNG icons in `Frontend/public/icons`.

### Pilot mode: pricing off, self sign-up on

GymFlow starts with pricing switched off for the pilot with local gyms: every gym gets every feature with no limits, no prices are shown, and `/pricing` sends visitors to `/signup`, where an owner creates their gym. To open pricing later, set `PRICING_ENABLED=true` in `.env`, rebuild the frontend and restart the API (without Docker: `PRICING_ENABLED=true` for the API and `NEXT_PUBLIC_PRICING_ENABLED=true` for `npm run build`). `SELF_SIGNUP_ENABLED=false` closes sign-up and leaves "Book a demo". Details: [ADR 0008](docs/adr/0008-pilot-without-pricing-and-self-signup.md).

## Daily job

`python -m app.jobs.daily` does these things in each gym's timezone, each gym on its own so one failure doesn't stop the rest:

- marks lapsed memberships expired;
- queues reminders: 7, 3 and 1 days before a plan ends, for money still due, and for members who stopped coming;
- moves gyms whose paid plan has ended back to Starter;
- closes visits and staff shifts nobody checked out of before today.

Then it clears failed-login rows older than a day, expired sign-in sessions and old reset links.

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
| `Frontend/app/(app)` | Signed-in screens: one folder per screen, plus the printable invoice |
| `Frontend/app/(site)` | Public website: landing, pricing (closed in the pilot), contact, privacy, terms, delete-account |
| `Frontend/public` | Icons, service worker (`sw.js`), offline page |
| `Frontend/lib` | API client (cookie session, refresh), session, English/Hindi dictionary, website settings (`site.ts`) |
| `scripts` | Database backup and restore, icon generator |
| `docs` | Architecture, decisions (ADRs), launch checklist, phone-app plan |
| `.github/workflows/ci.yml` | CI pipeline |
