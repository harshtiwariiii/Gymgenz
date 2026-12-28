# ADR 0012: Joining form, staff attendance and payments from the member app

**Status:** accepted, 2026-12-28.

**Context.** Reviews of gym apps and what small gyms in India say about their registers point at the same gaps: renewals and dues chased by hand, UPI payments scattered over screenshots, slow or confusing desk work, no picture of the month's money, and a painful move from Excel. GymFlow's owner also asked for a joining form in place of the paper register and attendance for staff.

**Decisions.**

- **Joining form.** Each gym can switch on a form at `/join/<code>`, printed as a QR poster. The page is public, so it is limited: a rate limit per IP, a cap on waiting forms per gym, a hidden field for bots, and an answer that never says whether a number or email is already known. A form creates nothing but a `join_requests` row. The desk checks it and accepts, which creates the member, the login (if they chose a password), the plan and the first payment in one transaction, or rejects it, which deletes it. Passwords are hashed on arrival. A new code makes an old poster stop working.
- **Staff attendance.** Receptionists and trainers clock in and out from their own login (`staff_shifts`). A partial unique index allows one open shift per person, whatever two taps at once do. A forgotten clock-out is closed as `missed_out` with unknown hours, never guessed. Only the owner can add, correct or delete a shift, and each change is in the activity log. There is no location check: someone could clock in from home, and the owner has the times to compare.
- **Payments from the member app, without a gateway.** The member picks a bill or a plan, pays the gym's own UPI id through a link or QR code, and sends the 12-digit reference (`payment_claims`). GymFlow cannot see the gym's bank account, so a claim counts for nothing until the desk finds the reference there and confirms. Confirming records the payment and, for a plan, sells the membership at the price the member saw. References are unique per gym across claims and payments; a voided payment gives its reference back. The trade-off: a gateway would confirm by itself, but charges a fee per payment and needs the gym's KYC; this costs nothing and needs a person to look.
- **Two desks at once.** Selling a plan, accepting a form and confirming a claim lock the member, form or claim row first and check again. Before this, two desks renewing one member at the same moment could both succeed.
- **Reminders** now also cover money still due and members who stopped coming. Each has a dedupe key, so the hourly job can run any number of times. Someone who has already renewed gets none. A person still opens WhatsApp and presses send.
- **Members from Excel.** Pasted cells or a CSV are checked first (`dry_run`) and saved only after the owner has seen the result for each row. Rows with mistakes are left out, and numbers that already exist are skipped, so the same sheet can be pasted again. A due from the old register becomes an invoice.
- **The list belongs to the gym.** `members.csv` has the columns the import reads, so a gym can leave with its members, plans and dues, or come back. `payments.csv` lists every payment, cancelled ones included.
- **The QR card without internet.** The member's phone keeps their own card (picture, name, gym) in localStorage and the offline page shows it. Signing out removes it. Someone holding the unlocked phone could see the card, which is already true of the app.
- **Trainers do not see money.** `GET /dashboard/summary` leaves revenue and dues empty for them, and the business overview is for the owner and the front desk.

**Not built.** Sending WhatsApp messages automatically needs a Meta business account, approved templates and a fee per message. Fingerprint and face devices need the hardware. Automatic UPI confirmation needs a payment gateway account.

**Consequences.** Four migrations: `staff_shifts`, `join_requests` with the gym's code, `payment_claims`, and one that frees the reference of a voided payment so the corrected entry can use it. Exports and erasure cover the new rows that belong to a member.
