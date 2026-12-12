#!/bin/sh
# Restore a backup into the running postgres service (replaces current data).
#   scripts/restore.sh backups/gymflow-20261213-0200.dump
# Stop the backend and scheduler first:  docker compose stop backend scheduler
set -eu
dump="${1:?Usage: scripts/restore.sh <file.dump>}"
docker compose exec -T postgres sh -c 'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$dump"
echo "Restored $dump. Start the app again: docker compose up -d backend scheduler"
