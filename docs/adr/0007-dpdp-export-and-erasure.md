# ADR 0007: DPDP export and erasure

**Status:** accepted, 2026-12-13

**Context.** India's Digital Personal Data Protection Act, 2023 gives people the right to get a summary of their data and to have it erased once it is no longer needed, while tax law requires a gym to keep its accounts. App stores also require an in-app and web way to delete an account.

**Decision.**
- **Export:** `GET /me/export` (member) and `GET /members/{id}/export` (owner) return everything held about a member as JSON: profile, memberships, attendance, payments, invoices, food logs, workout sets and notifications.
- **Request:** a member asks from *My account* (`POST /me/erasure-request`); the owner gets a notification and an audit entry, and the member list shows the request.
- **Erase:** the owner runs `POST /members/{id}/erase`. It deletes food logs, workout sets, notifications, sessions, reset tokens and devices; disables the login and replaces its email; replaces name, phone, email, address, emergency contact and body weight; issues a new random QR token; deletes the owner's notice of the request; clears the reasons typed when a membership was cancelled or a payment voided; empties the text of audit lines about the member, their memberships and their payments, found by id so another member with a similar name is untouched; archives the member.
- **Kept:** invoices, payments and check-in times, with amounts and dates only, because the gym must keep its books.
- Backups are kept 14 days, so erased data leaves backups within 14 days.

**Consequences.**
- Erasure can't be undone; the owner sees a warning first and can download the data before.
- Totals in reports stay correct after an erasure.
- Gym-level deletion (closing a whole gym's account) is still a manual support task; see LAUNCH.md.
