# GymFlow architecture

GymFlow is a modular monolith: one FastAPI service and one PostgreSQL database shared by every gym, with every tenant row tagged by `gym_id`. Scheduled jobs and outside services (UPI apps, WhatsApp) sit at the edges.

## System

```mermaid
flowchart LR
  staff[Staff browser<br/>owner, desk, trainer] --> web[Next.js app<br/>PWA, English/Hindi]
  member[Member phone<br/>PWA] --> web
  web -->|JSON /api/v1, Bearer JWT| api[FastAPI<br/>routes → services → repositories]
  api --> db[(PostgreSQL<br/>gym_id on every tenant row)]
  job[Daily job<br/>python -m app.jobs.daily] --> db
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
  C->>D: Authorization: Bearer access token
  D->>D: decode JWT (type=access), load user, check role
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
- Logging a food stores the grams and a snapshot: `kcal = kcal_per_100g × grams ÷ 100` (same for macros). Sending no grams logs one serving; `servings: 1.5` logs one and a half.
- `PATCH /nutrition/logs/{id}` with new grams recomputes the snapshot, so the bowl size can be corrected at any time. Snapshots keep history stable if a catalogue value is later corrected.
- `GET /nutrition/day` returns entries, totals by meal and the member's daily target; `GET /nutrition/trend` returns daily totals.

## Strength tracker

- Each logged set stores weight, reps and an **estimated one-rep max** (Epley): `e1RM = load × (1 + reps ÷ 30)`, or the load itself for a single rep. For bodyweight exercises the load is the member's body weight plus any added weight.
- `GET /strength/progress?weeks=N` groups sets by ISO week (Monday start):
  - per exercise: best e1RM, top weight, volume (weight × reps) and sets for each trained week; change from the previous trained week in kg and %; **average weekly gain** = (latest best − first best) ÷ weeks between them;
  - per muscle: weekly volume and sets of all its exercises, the mean week-over-week change of those exercises, and the mean of their average weekly gains.
- The calculation is a pure function (`build_progress`) with its own unit test.

## Scheduled work

`app.jobs.daily` runs once a day per gym in the gym's timezone: it marks lapsed memberships `expired`, then creates one reminder per membership for 7, 3 and 1 days before expiry. Each reminder carries `dedupe_key = renewal:<membership id>:<days>` (unique), so re-runs create nothing new. GET requests never change data.

## Security

- 30-minute access tokens and 7-day refresh tokens; each token has a `type` claim, so neither can stand in for the other.
- Login is rate-limited (5 failures per IP and email per 15 minutes, in-process; move to Redis when running more than one API replica).
- The API refuses to start outside `dev`/`test` with the default or a short JWT secret.
- Members are archived, not hard-deleted, so payment and attendance history keeps its foreign keys. DPDP export and erasure are still to do.

## SaaS tiers

Defined in `Backend/app/core/saas.py`: Starter (free, 50 members), Basic (₹299/month, 300 members), Pro (₹599/month, unlimited). Adding a member over the limit returns 402. The platform admin onboards a gym (gym, owner login and four starter plans) in one call and can change the tier or suspend a gym.
