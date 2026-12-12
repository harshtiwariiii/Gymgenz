# ADR 0006: Rotating refresh tokens with reuse detection

**Status:** accepted, 2026-12-13

**Context.** A refresh token worked for seven days however many times it was used. Anyone who copied one (from a shared phone, a backup, a leaked log) could keep making new access tokens until it expired, and nothing would notice. A future phone app makes this more likely, because it stores the refresh token on the device.

**Decision.**
- Each refresh token's `jti` names a row in `refresh_sessions` (user, expiry, IP, user agent). Using it marks the row used and issues a new pair.
- A token used again within 20 seconds gets a fresh pair too: two browser tabs refreshing at once is normal.
- A token used again later is treated as theft: every session of that user ends (`token_version` + 1, all rows revoked) and `auth.refresh_reuse` is written to the audit log.
- Logout, password change and password reset revoke the user's sessions.
- Expired rows are deleted by the daily job.

**Consequences.**
- A stolen refresh token works at most until the real owner's next refresh, and then locks both out, which is visible.
- One extra row per sign-in or refresh; small next to attendance.
- Clients must always store the newest refresh token they receive (the web app does this through cookies automatically; the phone app must do it explicitly, see MOBILE.md).
