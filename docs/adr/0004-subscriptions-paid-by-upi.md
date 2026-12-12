# ADR 0004: GymFlow subscriptions paid by UPI, recorded by the platform

**Status:** accepted, 2026-12-12

**Context.** Paid tiers existed, but nothing collected the money and nothing ended a tier. Payment gateways (Razorpay, Cashfree) need KYC, take about 2% a payment, and need webhook handling. Early customers are a few dozen small gyms whose owners already pay by UPI every day.

**Decision.**
- A gym's plan has an end date, `subscription_valid_until`.
- Gym settings shows a UPI pay link to `PLATFORM_UPI_ID` for each paid tier.
- The platform admin records each payment (`POST /gyms/{id}/subscription`: plan, months, amount, UPI reference, which must be unique). Paying again for the same plan adds the months after the current end date. Changing plan starts the new plan today.
- Once the end date passes, the gym gets Starter limits at once. The daily job then records the drop to Starter in the audit log.
- Every payment is kept in `subscription_payments`.

**Consequences.**
- No gateway fees and no KYC wait.
- Someone has to match UPI references by hand, which works for tens of gyms, not thousands.
- When that stops working, a gateway webhook can call the same "record payment" logic. The data model doesn't change.
