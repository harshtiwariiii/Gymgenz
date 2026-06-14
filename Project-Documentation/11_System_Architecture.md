# System Architecture

## Purpose

The architecture separates presentation, API, service, repository, and database layers. Attendance and notifications use adapter-ready designs so QR, biometrics, RFID, email, SMS, WhatsApp, and push can be added incrementally.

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
