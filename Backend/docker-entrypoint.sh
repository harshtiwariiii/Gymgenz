#!/bin/sh
# Apply migrations and seed reference data before the main command.
# Set RUN_MIGRATIONS=false for one-off jobs (python -m app.jobs.daily).
set -e
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  alembic upgrade head
  python -m app.seed
fi
exec "$@"
