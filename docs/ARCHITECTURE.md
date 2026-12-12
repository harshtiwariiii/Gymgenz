# GymFlow architecture

GymFlow is a modular monolith: one FastAPI service and one PostgreSQL database shared by every gym, with every tenant row tagged by `gym_id`. Scheduled jobs and outside services (UPI apps, WhatsApp) sit at the edges.

## System

```mermaid
flowchart LR
  staff[Staff browser<br/>owner, desk, trainer] --> web[Next.js app<br/>PWA, English/Hindi]
  member[Member phone<br/>PWA] --> web
  web -->|JSON /api/v1, httpOnly session cookie| api[FastAPI<br/>routes → services → repositories]
  api --> db[(PostgreSQL<br/>gym_id on every tenant row)]
  migrate[migrate<br/>alembic + seed, runs once] --> db
  job[scheduler<br/>daily job every hour] --> db
  web -.->|wa.me link| wa[WhatsApp]
  web -.->|upi://pay link| upi[Any UPI app]
```

The API never sends messages or takes money itself yet. It builds WhatsApp click-to-chat links and UPI pay links, which open the person's own apps. See [ADR 0002](adr/0002-zero-cost-whatsapp-and-upi.md).

## Request path and tenant isolation

```mermaid
sequenceDiagram
  participant C as Client
  participant D as deps.scope_for(roles)
  participant S as Service
  participant R as Repository
  C->>D: session cookie (+ X-Requested-With on writes) or Bearer token
  D->>D: decode JWT (type=access, ver = user.token_version), load user, check role
  D->>D: gym = user's gym (super admin: X-Gym-Id header)
  D->>S: Scope(user, gym)
  S->>R: every query with gym_id = scope.gym_id
  S->>S: every incoming id checked with get_owned() → 404 if another gym's
  S-->>C: JSON (money as exact decimal strings)
```

Rules that hold everywhere:

1. Every tenant route takes `Depends(scope_for(...))`; the gym id is decided in one place.
2. Every id from a request (member, plan, membership, notification, food log, set) is loaded with `get_owned()`, which returns 404 for another gym's row, the same as for a missing one.
3. Members act only on their own record (`resolve_member`); staff name a member of their own gym.
4. `tests/test_tenant_isolation.py` checks each endpoint that takes an id.
5. Every change made by a person (members, logins, payments, plans, foods, exercises, gym settings) adds an `audit_logs` row in the same transaction. The owner reads it at `GET /audit`.

## Data model

```mermaid
erDiagram
  GYM ||--o{ USER : staff
  GYM ||--o{ MEMBER : has
  GYM ||--o{ MEMBERSHIP_PLAN : sells
  MEMBER ||--o{ MEMBERSHIP : holds
  MEMBERSHIP_PLAN ||--o{ MEMBERSHIP : of
  MEMBER ||--o{ ATTENDANCE_RECORD : visits
  MEMBER ||--o{ PAYMENT : pays
  MEMBERSHIP ||--o| INVOICE : billed_by
  INVOICE ||--o{ PAYMENT : paid_by
  PAYMENT ||--o{ PAYMENT : settles
  GYM ||--o{ SUBSCRIPTION_PAYMENT : pays_gymflow
  GYM ||--o{ AUDIT_LOG : records
  MEMBER ||--o{ NOTIFICATION : receives
  MEMBER ||--o{ FOOD_LOG : eats
  FOOD ||--o{ FOOD_LOG : portion_of
  MEMBER ||--o{ WORKOUT_SET : lifts
  EXERCISE ||--o{ WORKOUT_SET : of
  USER |o--o| MEMBER : "member login"
```

`FOOD` and `EXERCISE` rows with `gym_id = NULL` are the shared catalogue every gym sees; a gym can add its own. Money is `Numeric(10,2)` and `Decimal` in Python. Times are stored in UTC; "today" is computed in the gym's timezone (default `Asia/Kolkata`).

## Calorie tracker

- `FOOD` holds kcal, protein, carbs and fat **per 100 g**, plus a typical serving (`katori 150 g`, `roti 40 g`, `glass 250 g`). The seed loads 42 common Indian foods with Hindi names; the values are approximate.
- Logging a food stores the grams and a snapshot: `kcal = kcal_per_100g × grams ÷ 100 + 45 × extra_oil_tsp` (same for macros; oil adds 5 g fat a teaspoon). Sending no grams logs one serving; `servings: 1.5` logs one and a half. Oil is the biggest difference between home kitchens, so each entry records it.
- `PATCH /nutrition/logs/{id}` with new grams or oil recomputes the snapshot, so the bowl size can be corrected at any time. Snapshots keep history stable if a catalogue value is later corrected.
- Owners and trainers add, correct (`PATCH`) and delete (`DELETE`) their gym's own foods. The shared catalogue is read-only. A food that has been logged can't be deleted (409).
- Log dates can't be in the future.
- `GET /nutrition/day` returns entries, totals by meal and the member's daily target; `GET /nutrition/trend` returns daily totals.

## Strength tracker

- Each logged set stores weight, reps and an **estimated one-rep max** (Epley): `e1RM = load × (1 + reps ÷ 30)`, or the load itself for a single rep. Reps above 12 count as 12, because the formula overestimates high-rep sets; 12 is a safe lower bound.
- For bodyweight exercises the load is the member's body weight plus any added weight. Logging one without a saved body weight returns 422. Members save their own weight with `PUT /strength/body-weight`.
- `GET /strength/progress?weeks=N` groups sets by ISO week (Monday start):
  - per exercise: best e1RM, top weight, volume (weight × reps) and sets for each trained week; change from the previous trained week in kg and %; **average weekly gain** = (latest best − first best) ÷ weeks between them;
  - per muscle: an exercise counts fully for its main muscle and at half weight for each helper muscle (`secondary_muscles`; bench press: chest, plus triceps and shoulders at 0.5). Weekly volume, week-over-week change and average weekly gain are weighted means over those exercises. Sets are counted for main muscles only.
- The calculation is a pure function (`build_progress`) with its own unit test.

## Billing inside a gym

- Creating a membership issues an invoice for the plan price.
- A payment linked to the membership or invoice reduces the invoice's `due_amount`; its status moves from `pending` to `partial` to `paid`.
- A payment also has its own due (`amount − paid_amount`). `POST /payments/{id}/settle` collects some or all of it: it records a new payment with `settles_payment_id` and lowers the earlier payment's due. So the dashboard's "dues outstanding" goes down.
- UPI references are unique per gym.

## Scheduled work

`app.jobs.daily` works per gym, in the gym's own timezone:

1. Moves a lapsed paid plan back to Starter.
2. Marks lapsed memberships `expired`.
3. Creates one reminder per membership for 7, 3 and 1 days before expiry. Each reminder carries `dedupe_key = renewal:<membership id>:<days>` (unique), so re-runs create nothing new. A reminder goes out on WhatsApp only on Basic or Pro, and only with the member's consent; otherwise it stays in the app.

After the gyms, it deletes failed-login rows older than a day. The `scheduler` service runs the job every hour, so each gym is handled within an hour of its own midnight. GET requests never change data.

## Security

- 30-minute access tokens and 7-day refresh tokens. Each token has a `type` claim, so neither can stand in for the other, and a `ver` claim that must match `users.token_version`.
- Logging out, resetting a password, or switching off or archiving a member's login bumps `token_version`, which ends every session of that user.
- The web app keeps its tokens in **httpOnly cookies** (`SameSite=Lax`, `Secure` outside dev). Page scripts can't read them. Writes made with a cookie must carry `X-Requested-With`, which a cross-site page can't add without passing CORS. API clients still use Bearer tokens. See [ADR 0003](adr/0003-httponly-cookie-sessions.md).
- Login is rate-limited: 5 failures per IP and email per 15 minutes. The failures are counted in the `login_failures` table, so every API replica sees the same count.
- uvicorn runs with `--proxy-headers`, so behind a reverse proxy the limiter sees the real client IP. `X-Forwarded-For` is trusted only from `FORWARDED_ALLOW_IPS`.
- Migrations take a PostgreSQL advisory lock. Compose runs them in a one-off `migrate` service before any API container starts.
- The member CSV export escapes cells that Excel would run as formulas (`=`, `+`, `-`, `@`). Plain phone numbers are left as they are.
- The API refuses to start outside `dev`/`test` with the default or a short JWT secret.
- Members are archived, not hard-deleted, so payment and attendance history keeps its foreign keys. DPDP export and erasure are still to do.

## SaaS tiers

Defined in `Backend/app/core/saas.py` and enforced on the server:

| Plan | Price | Members | Staff logins besides the owner | Adds |
|---|---|---|---|---|
| Starter | free | 50 | 1 | members, QR attendance, payments, calorie and strength trackers |
| Basic | ₹299/month | 300 | 3 | WhatsApp reminder links, UPI payment links |
| Pro | ₹599/month | no limit | no limit | CSV export |

- Going over a limit, or using a feature the plan lacks, returns 402 with the plan that unlocks it.
- A paid plan runs until `subscription_valid_until`. After that date it counts as Starter straight away, and the daily job records the change.
- Gyms pay GymFlow through a UPI link in Gym settings (`PLATFORM_UPI_ID`). The platform admin records the payment (`POST /gyms/{id}/subscription`), which extends the plan by the months paid. See [ADR 0004](adr/0004-subscriptions-paid-by-upi.md).
- The admin can also set a plan by hand with no end date (for trials or support), onboard a gym in one call, or suspend a gym.
