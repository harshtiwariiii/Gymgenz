# Software Requirements Specification

## Purpose

The system is a SaaS application with a Next.js frontend, FastAPI backend, PostgreSQL database, JWT authentication, and Docker deployment. The software exposes API-first workflows for every core feature.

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
