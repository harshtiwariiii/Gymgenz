# User Stories

## Purpose

As an owner, I need a dashboard so I can see revenue, attendance, renewals, and inactive members. As a receptionist, I need fast member lookup and QR attendance. As a trainer, I need member visibility. As a member, I need renewal and payment clarity.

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
