# ADR 0003: Browser sessions in httpOnly cookies

**Status:** accepted, 2026-12-12

**Context.** The web app kept its access and refresh tokens in `localStorage`. Any script on the page, for example one injected through a cross-site scripting (XSS) bug or a compromised npm package, could read them and use the account from anywhere for up to seven days. Logging out only deleted the browser's copy, so a stolen token kept working.

**Decision.**
- When a request carries `X-Requested-With`, login and refresh return the tokens as cookies:
  - `gf_access`: `HttpOnly`, `SameSite=Lax`, `Path=/`.
  - `gf_refresh`: the same, with `Path=/api/v1/auth`.
  - Both are `Secure` outside dev.
  - The JSON body then carries no tokens.
- A write authenticated by cookie (any method other than GET, HEAD or OPTIONS) must carry `X-Requested-With`, or it gets 403. A cross-site page can only add that header after a CORS preflight, and only GymFlow's own origins pass the preflight. This is the CSRF guard; `SameSite=Lax` is a second layer.
- Each token carries `ver` = `users.token_version`. Logout, a password reset, or switching off a login increments it, which ends the user's sessions on every device.
- API clients that send no `X-Requested-With` still get tokens in the body and use `Authorization: Bearer`.

**Consequences.**
- Page scripts can no longer read the tokens, and logout really ends the session.
- The app and the API must be on the same site, for example `localhost` and `localhost`, or `app.gymflow.in` and `api.gymflow.in` with `COOKIE_DOMAIN=.gymflow.in`.
- Logging out signs the user out on all devices, not only the current one. Per-device sessions would need a sessions table.
