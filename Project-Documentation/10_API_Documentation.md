# API Documentation

## Purpose

The API is versioned under /api/v1 and includes auth, gyms, users, members, membership-plans, memberships, attendance, payments, invoices, notifications, dashboard, and reports endpoints. FastAPI OpenAPI docs are available at /docs.

## MVP Decisions

- Multi-tenant architecture centered on gyms.
- JWT authentication with role-based permissions.
- Repository and service layers for clean boundaries.
- Manual payment tracking for the first release.
- Internal notification queue with provider-ready channel design.

## Acceptance Criteria

- The feature or document is usable by a startup team.
- The implementation supports future scale without rewriting the core.
- The artifacts are clear enough for engineering, product, and business stakeholders.
