# Functional Requirements

## Purpose

Users can authenticate, manage members, configure membership plans, assign memberships, record QR check-ins/check-outs, capture payments, view notifications, and inspect reports.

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
