# ADR 0001: Shared database, shared schema, gym_id on every row

**Status:** accepted, 2026-12-12

**Context.** One developer, many small gyms, small load (planning figure: 100 gyms × 300 members). Each gym must see only its own data.

**Decision.** One PostgreSQL database and schema for all gyms. Every tenant table has `gym_id`. The API decides the caller's gym in one dependency (`scope_for`) and loads every incoming id through `get_owned()`, which returns 404 for another gym's row.

**Consequences.** Cheapest to run, and one migration updates every gym. One missed check leaks data, so every endpoint that takes an id has a tenant-isolation test. Next guard when there are real customers: PostgreSQL row-level security keyed on a per-request `gym_id` setting. Database-per-tenant only for a very large customer.
