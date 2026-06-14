# Problem Statement

## Purpose

Gym owners still run attendance, renewals, payments, and member follow-up through paper registers, WhatsApp, and spreadsheets. This creates missed renewals, unclear inactive-member visibility, messy payment records, and no reliable operating dashboard.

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
