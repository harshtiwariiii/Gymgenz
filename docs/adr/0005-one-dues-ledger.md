# ADR 0005: One dues ledger, and voids instead of deletes

**Status:** accepted, 2026-12-13

**Context.** Money owed was tracked twice: on the invoice (`due_amount`) and on each payment (`amount − paid_amount`). Paying against an invoice lowered one but not always the other, so the dashboard could say ₹1,199 while the unpaid invoice said ₹999. There was also no way to undo a wrong payment except editing the database, and an overpayment was silently cut down.

**Decision.**
- Dues = open invoices' `due_amount` + the own due of payments **not** linked to an invoice. A payment against an invoice records only money received and may not exceed what is still owed (422).
- `settle` applies only to unlinked payments (409 otherwise).
- Wrong or refunded payments are **voided** by the owner with a reason: the row stays (`status=void`, who, when, refunded or not), its money goes back onto what it paid, and revenue and dues skip it. Nothing is deleted. *(Changed 2026-12-28: a refund no longer rewrites the day it was paid. It counts there and comes off the day it was given back. The owner can also write off an invoice, `written_off`.)*
- Cancelling a membership closes its invoice (`void` if unpaid, `cancelled` if part-paid) so its due leaves the dues list.
- Invoice numbers restart each financial year per gym (`INV/26-27/00001`, at most 16 characters as GST requires), allocated under a row lock.

**Consequences.**
- The dashboard, the dues list and the invoices always show the same total.
- The money history is complete for audits; mistakes are visible, not erased.
- Existing data was migrated (`c4e8b2f61d90`): invoice-linked payments were rewritten to amount = paid, and invoice dues recomputed.
