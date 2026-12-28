# GymFlow architecture

GymFlow is a modular monolith: one FastAPI service and one PostgreSQL database shared by every gym, with every tenant row tagged by `gym_id`. Scheduled jobs and outside services (UPI apps, WhatsApp) sit at the edges.

## System

```mermaid
flowchart LR
  visitor[Gym owner browsing] --> site[Website<br/>/, /signup, /contact, legal]
  site -->|POST /public/leads| api
  staff[Staff browser<br/>owner, desk, trainer] --> web[Next.js app<br/>PWA, English/Hindi]
  member[Member phone<br/>PWA, later store app] --> web
  web -->|JSON /api/v1, httpOnly session cookie| api[FastAPI<br/>routes → services → repositories]
  api --> db[(PostgreSQL<br/>gym_id on every tenant row)]
  migrate[migrate<br/>alembic + seed, runs once] --> db
  job[scheduler<br/>daily job every hour] --> db
  backup[backup<br/>pg_dump daily, 14 kept] --> db
  api -.->|SMTP| mail[Password-reset email]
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
  USER ||--o{ STAFF_SHIFT : works
  GYM ||--o{ JOIN_REQUEST : receives
  MEMBER ||--o{ PAYMENT_CLAIM : "says they paid"
  PAYMENT_CLAIM |o--o| PAYMENT : confirmed_as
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

- Each logged set stores weight, reps, the **load** (`load_kg`), the optional answer to “how many more could you do?” (`reps_left`, 0 to 3) and an **estimated one-rep max**, the mean of Epley and Brzycki: `e1RM = load × ((1 + r ÷ 30) + 36 ÷ (37 − r)) ÷ 2` with `r = reps + reps_left`, or the load itself when `r` is 1. `r` above 12 counts as 12, because the formulas overestimate high-rep sets; 12 is a safe lower bound. The result is rounded once, to 0.01 kg, halves up.
- For bodyweight exercises the load is the member's body weight at the time plus any added weight; for others it is the weight. Volume (load × reps) and top weight use the load, so pull-ups and dips count. Logging one without a saved body weight returns 422. Members save their own weight with `PUT /strength/body-weight`.
- `GET /strength/progress?weeks=N` groups sets by ISO week (Monday start):
  - per exercise: best e1RM, top weight, volume (weight × reps) and sets for each trained week; change from the previous trained week in kg and %; **average weekly gain** = the slope of a least-squares line through all the weekly bests (`trend_per_week`), and the % is that slope over the line's starting value, so one unusually good or bad week doesn't swing it;
  - per muscle: an exercise counts fully for its main muscle and at half weight for each helper muscle (`secondary_muscles`; bench press: chest, plus triceps and shoulders at 0.5). Weekly volume, week-over-week change and average weekly gain are weighted means over those exercises. Sets are counted for main muscles only.
- The calculation is a pure function (`build_progress`) with its own unit test.

## Billing inside a gym

One ledger, so the dashboard and the invoices always agree. See [ADR 0005](adr/0005-one-dues-ledger.md).

- Creating a membership issues an invoice for the plan price. Numbers are `INV/<FY>/<seq>`, counted per gym and per Indian financial year (April to March) under a row lock on the gym.
- **Dues** = the `due_amount` of open invoices (`pending`, `partial`) + the own due of payments not linked to an invoice. Nothing is counted twice.
- A payment against an invoice records only money received (`amount = paid_amount`, due 0) and may not exceed what the invoice still owes (422). The invoice moves `pending → partial → paid`.
- A payment with no invoice can carry its own due (`amount − paid_amount`); `POST /payments/{id}/settle` collects it later. Settling an invoice-linked payment returns 409: pay the invoice instead.
- **Void, never delete** (owner only): `POST /payments/{id}/void` with a reason, optionally marked refunded. The row stays with `status=void`; what it paid goes back onto the invoice or the original payment. An entry made by mistake stops counting. A refund (`refunded=true`) keeps counting on the day it was paid and comes off the day it was given back (`voided_at`), so a cash box already counted still matches. A payment that later payments settled must have those voided first (409).
- Cancelling a membership closes its open invoice: `void` if nothing was paid, `cancelled` otherwise, and its due drops to 0.
- **Write off** (owner only): `POST /invoices/{id}/write-off` with a reason, for a bill nobody will pay, also when its membership has ended. The invoice becomes `written_off` with due 0; what was paid stays. Refused (409) while a UPI payment for it waits to be checked.
- **GST**, when the gym has a GSTIN: each invoice stores the rate, taxable value and tax (prices inclusive by default: taxable = price × 100 ÷ (100 + rate)), SAC 999723, and splits CGST/SGST equally on the printable invoice (`GET /invoices/{id}`). No GSTIN, no tax lines.
- UPI references are unique per gym; a duplicate returns 409, also when two requests race.
- Row locks (`SELECT … FOR UPDATE` on PostgreSQL) guard invoice numbers, plan limits and settlements.

## Memberships

- Leave `start_date` empty to renew: the new membership starts the day after the current one ends. Two active memberships of a member may not overlap (409).
- `freeze` (1–90 days) pauses a membership and pushes its end date out; `unfreeze` ends the pause early and gives back the unused days. Check-in during a freeze says so.
- `cancel` (owner, with a reason) ends a membership and closes its invoice as above.

## Front desk

Joining forms, staff attendance, payments from the member app, import from Excel and today's list: how they work and why is in [ADR 0012](adr/0012-front-desk-tools.md). The one public write among them, `POST /public/join/{code}`, is rate-limited per IP, capped per gym and creates only a request that a person has to accept.

## Scheduled work

`app.jobs.daily` works per gym, in the gym's own timezone:

1. Moves a lapsed paid plan back to Starter.
2. Marks lapsed memberships `expired`.
3. Creates one reminder per membership for 7, 3 and 1 days before expiry. Each reminder carries `dedupe_key = renewal:<membership id>:<days>` (unique), so re-runs create nothing new. A reminder goes out on WhatsApp only on Basic or Pro, and only with the member's consent; otherwise it stays in the app. Members see their reminders under *My card* (`GET /me/notifications`).
4. Closes visits left open before today (`auto_closed`, no duration), so a forgotten check-out never swallows the next visit.

Each gym runs in its own try/rollback: one gym's error is logged and the rest still run. After the gyms, it deletes failed-login rows older than a day, expired refresh sessions and used reset tokens. The `scheduler` service runs the job every hour, so each gym is handled within an hour of its own midnight. GET requests never change data.

## Security

- 30-minute access tokens and 7-day refresh tokens. Each token has a `type` claim, so neither can stand in for the other, and a `ver` claim that must match `users.token_version`.
- **Refresh tokens rotate.** Each one names a row in `refresh_sessions` and works once. Using an already-used one more than 20 seconds later (a stolen copy) ends every session of that user and writes `auth.refresh_reuse` to the audit log. See [ADR 0006](adr/0006-refresh-token-rotation.md).
- Passwords: PBKDF2-SHA256 with 600,000 iterations (`PASSWORD_HASH_ITERATIONS`), stored with their iteration count and upgraded at the next login. Unknown emails still run one hash, so timing doesn't reveal which accounts exist.
- Change password (`/auth/change-password`), forgot password (emails a 30-minute single-use link; the answer is the same whether or not the email exists), and owner-managed staff logins (`PATCH /users/{id}`: role, on/off, new password). A super admin can set an owner's password (`POST /gyms/{id}/owner-password`).
- Logging out, resetting a password, or switching off or archiving a member's login bumps `token_version`, which ends every session of that user.
- The web app keeps its tokens in **httpOnly cookies** (`SameSite=Lax`, `Secure` outside dev). Page scripts can't read them. Writes made with a cookie must carry `X-Requested-With`, which a cross-site page can't add without passing CORS. API clients still use Bearer tokens. See [ADR 0003](adr/0003-httponly-cookie-sessions.md).
- Login is rate-limited in the `login_failures` table, shared by every API replica: 5 failures per IP and email, 20 per email from any IP, 50 per IP, each per 15 minutes. Password-reset requests and website demo requests are capped at 5 per IP.
- Security headers on every API answer (`nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, a deny-all CSP, HSTS when cookies are secure, `no-store` on `/auth`). The website sends its own CSP limited to itself and the API origin. Request ids are checked against `[A-Za-z0-9._-]{1,64}` and log lines are JSON, so a crafted header can't forge log entries.
- uvicorn runs with `--proxy-headers`, so behind a reverse proxy the limiter sees the real client IP. `X-Forwarded-For` is trusted only from `FORWARDED_ALLOW_IPS`.
- Migrations take a PostgreSQL advisory lock. Compose runs them in a one-off `migrate` service before any API container starts.
- The member CSV export escapes cells that Excel would run as formulas (`=`, `+`, `-`, `@`). Plain phone numbers are left as they are.
- The API refuses to start outside `dev`/`test` with the default or a short JWT secret, with `SEED_DEMO=true`, or with a `BOOTSTRAP_ADMIN_PASSWORD` under 12 characters. The first super admin comes from `BOOTSTRAP_ADMIN_EMAIL`/`PASSWORD` or `python -m app.cli create-admin`.
- Members are archived, not hard-deleted, so payment and attendance history keeps its foreign keys.
- **DPDP Act:** members and owners can download everything held about a member as JSON; members can ask for deletion; the owner's erase removes personal details, logs, the login and devices, empties the text of audit lines about the member, their memberships and their payments, and keeps invoices and payments with amounts and dates only. See [ADR 0007](adr/0007-dpdp-export-and-erasure.md).
- QR codes can be replaced (`/members/{id}/qr/rotate`, `/me/qr/rotate`); the old code stops checking in.
- PostgreSQL connections use `pool_pre_ping` and are recycled every 30 minutes. The `backup` service keeps 14 daily `pg_dump` files; `scripts/restore.sh` restores one.

## SaaS tiers

**Pilot (now):** `PRICING_ENABLED=false`, the default. Every gym is on a `pilot` tier with every feature and no limits, and no plan or price is shown on the website or in the app. Owners create their gym on `/signup`. See [ADR 0008](adr/0008-pilot-without-pricing-and-self-signup.md).

When pricing is switched on, these tiers are defined in `Backend/app/core/saas.py` and enforced on the server:

| Plan | Price | Members | Staff logins besides the owner | Adds |
|---|---|---|---|---|
| Starter | free | 50 | 1 | members, QR attendance, payments, calorie and strength trackers |
| Basic | ₹299/month | 300 | 3 | WhatsApp reminder links, UPI payment links |
| Pro | ₹599/month | no limit | no limit | CSV export |

- Going over a limit, or using a feature the plan lacks, returns 402 with the plan that unlocks it.
- A paid plan runs until `subscription_valid_until`. After that date it counts as Starter straight away, and the daily job records the change.
- Gyms pay GymFlow through a UPI link in Gym settings (`PLATFORM_UPI_ID`). The platform admin records the payment (`POST /gyms/{id}/subscription`), which extends the plan by the months paid. See [ADR 0004](adr/0004-subscriptions-paid-by-upi.md).
- A new gym on Basic or Pro gets a 14-day trial. Moving to another paid plan converts the days left into days of the new plan (`credit_days = days left × old price ÷ new price`), so nothing paid is lost.
- The admin can also set a plan by hand for trials or support, always with an end date at most a year ahead; onboard a gym in one call; or suspend a gym.

## Website and app launch

- The public website lives in the same Next.js app (`app/(site)`): landing, pricing (closed during the pilot), demo request, privacy policy, terms and the account-deletion page app stores ask for. Sign-in and gym sign-up are `/login` and `/signup`. The look is a black theme with one volt-lime accent (tokens in `tailwind.config.ts`, shared pieces in `components/ui.tsx`); printed invoices switch to black on white. Demo requests land in `leads`, which the super admin works through on the Platform page. Sitemap and robots are generated.
- The web app is installable (manifest with PNG and maskable icons, a service worker that caches only build files and shows an offline page; it never caches the API or signed-in pages).
- Store apps are prepared for, not built: `GET /public/meta` tells an app its minimum and latest version, `POST /me/devices` registers a push token, and bearer tokens with rotation already work for non-browser clients. The plan is in [MOBILE.md](MOBILE.md); the go-live checklist is in [LAUNCH.md](LAUNCH.md).
