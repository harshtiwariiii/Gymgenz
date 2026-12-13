# ADR 0008: Pilot without pricing, and self sign-up

**Status:** accepted, 2026-12-13

**Context.** GymFlow is being tested with local gyms before anyone pays. Showing plans and prices during the pilot puts owners off and makes the test about money instead of the product. Pilot gyms should get every feature, and the website should let an owner create their gym without waiting for a call.

**Decision.**
- One switch, `PRICING_ENABLED`, default `false`. While it is off, `effective_tier()` returns a `pilot` tier for every gym: all features, no member or staff limits. The stored tier and end date are kept, so turning pricing on puts each gym back on the tier it had.
- The website reads the same value at build time (`NEXT_PUBLIC_PRICING_ENABLED`; docker-compose passes `PRICING_ENABLED` to both). Off: no prices anywhere, `/pricing` redirects to sign-up and is left out of the sitemap, the FAQ and terms describe the free pilot, Gym settings shows "Pilot gym: everything included", and the Platform page hides plan, payment and paid-until controls. `GET /public/meta` and `GET /gyms/me/subscription` report `pricing_enabled`; UPI pay links are not sent while it is off.
- `POST /auth/signup` (switch `SELF_SIGNUP_ENABLED`, default `true`) creates the gym, its owner login and four example plans, writes a `gym.signup` audit entry, and signs the owner in. It needs accepted terms, allows 3 sign-ups per IP per hour (`SIGNUPS_PER_IP_PER_HOUR`), and quietly drops requests that fill the hidden `website` field. The website's `/signup` page uses it; `/contact` (book a demo) stays for owners who want help.
- Admin onboarding and self sign-up share `services/gym_service.create_gym`.

**Consequences.**
- To start charging: set `PRICING_ENABLED=true` in `.env`, rebuild the frontend, restart the API. Gyms then fall back to their stored tier (Starter for every self-signed-up gym), so tell pilot gyms at least 30 days before (the pilot terms promise this) and set paid tiers by hand on the Platform page where agreed.
- Sign-up answers 409 when an email already has a login, so it can confirm that an email is registered. Login and forgot-password still don't; the hourly limit keeps this slow. Email verification would close it and needs working SMTP.
- With no member limit, pages that list members fetch them 200 at a time until all are loaded (`allMembers()`), and the visit list carries member names from the API.
- A suspended gym's owner, staff and members can no longer sign in or refresh a session; they get a clear "account is paused" message instead of errors on every page.
