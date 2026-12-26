#!/bin/sh
# Optionally apply migrations and seed reference data before the main command.
# docker-compose runs them once in the `migrate` service and sets RUN_MIGRATIONS=false
# everywhere else. A single container on its own can leave the default (true);
# the PostgreSQL advisory lock in alembic/env.py keeps parallel starts safe anyway.
set -e
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  alembic upgrade head
  python -m app.seed
fi
exec "$@"
