# Migrations

The MVP ships with `Database/schema.sql` for Docker initialization and SQLAlchemy models for application-managed local development.

Production should use Alembic migration revisions generated from the SQLAlchemy models before the first hosted deployment.
