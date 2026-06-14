# Non Functional Requirements

## Purpose

The MVP must be maintainable, modular, tenant-aware, responsive, auditable, secure by default, and ready for horizontal scale through stateless API services and PostgreSQL indexing.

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
