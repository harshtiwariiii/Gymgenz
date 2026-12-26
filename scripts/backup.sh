#!/bin/sh
# Nightly PostgreSQL backup, run by the `backup` service in docker-compose.
# Writes a compressed custom-format dump to /backups and keeps BACKUP_KEEP_DAYS of them.
# Restore one with:  scripts/restore.sh /backups/gymflow-YYYYMMDD-HHMM.dump
# Copy /backups off this server too (rclone, S3, a second disk): a backup on the
# same disk as the database does not survive that disk dying.
set -eu
KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
EVERY_SECONDS="${BACKUP_EVERY_SECONDS:-86400}"
mkdir -p /backups
while true; do
  file="/backups/gymflow-$(date -u +%Y%m%d-%H%M).dump"
  if pg_dump --format=custom --no-owner --file="$file.partial"; then
    mv "$file.partial" "$file"
    echo "{\"event\":\"backup_ok\",\"file\":\"$file\",\"bytes\":$(wc -c < "$file")}"
  else
    rm -f "$file.partial"
    echo "{\"event\":\"backup_failed\"}" >&2
  fi
  find /backups -name 'gymflow-*.dump' -mtime +"$KEEP_DAYS" -delete
  sleep "$EVERY_SECONDS"
done
