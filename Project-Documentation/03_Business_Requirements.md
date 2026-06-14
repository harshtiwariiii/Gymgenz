# Business Requirements

## Purpose

The MVP must support multi-tenant gym operations, secure role-based access, member lifecycle management, QR attendance, manual payment tracking, renewal reminders, inactive member reporting, and owner dashboards.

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
