# Go-live checklist

For the first paying gyms. Items marked **(you)** need a decision or an account only the business can provide.

## Legal and business (you)

- [ ] Have a lawyer review `/privacy` and `/terms` (drafts in `Frontend/app/(site)/privacy` and `terms`), especially the refund rule, liability cap and courts.
- [ ] Appoint a grievance officer; set `NEXT_PUBLIC_GRIEVANCE_OFFICER` (name and email).
- [ ] Set `NEXT_PUBLIC_COMPANY_NAME`, `NEXT_PUBLIC_SUPPORT_EMAIL`, `NEXT_PUBLIC_SUPPORT_PHONE`.
- [ ] GST registration for GymFlow's own subscription income once required; gyms enter their own GSTIN in Gym settings.
- [ ] A written process for closing a whole gym's account (export for the owner, then delete), until it is automated.

## Infrastructure

- [ ] Domain with HTTPS for the website/app and the API on the same site (for example `gymflow.in` and `api.gymflow.in`), `COOKIE_DOMAIN=.gymflow.in` (cookies are `Secure` automatically outside dev).
- [ ] `.env` from `.env.example` with real values: `APP_ENV=prod`, a 32+ character `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `SEED_DEMO=false` (the API refuses to start otherwise), `CORS_ORIGINS`, `APP_BASE_URL`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SITE_URL`.
- [ ] First admin: `BOOTSTRAP_ADMIN_EMAIL` and a 12+ character `BOOTSTRAP_ADMIN_PASSWORD` for the first start, then remove them; or `docker compose run --rm backend python -m app.cli create-admin you@domain`.
- [ ] SMTP for password-reset email (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`). Without it, reset requests are accepted but no email is sent (logged as a warning).
- [ ] Backups: the `backup` service writes `./backups` daily and keeps `BACKUP_KEEP_DAYS` (14). Copy that folder off the server (object storage) every day, and **test a restore** with `scripts/restore.sh` before launch and monthly.
- [ ] `FORWARDED_ALLOW_IPS` set to the reverse proxy's address so rate limits see real client IPs.
- [ ] Uptime check on `GET /health` and alerting on `daily_job_gym_failed` log lines.
- [ ] Push the branch and let CI run on PostgreSQL and Python 3.13 (not run locally on this machine).

## Product

- [ ] Onboard one friendly gym first on Basic with a trial; watch a full renewal cycle (reminder → payment → invoice) before taking a second.
- [ ] Load each new gym's plans and prices with the owner on the demo call; import members from their register or Excel.
- [ ] Check every number on the website still matches `Backend/app/core/saas.py` (`Frontend/lib/site.ts` holds the copy).
- [ ] Phone apps: follow [MOBILE.md](MOBILE.md) when the web version has steady users.
