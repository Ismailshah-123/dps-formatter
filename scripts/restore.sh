#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh into the running Compose stack.
# DESTRUCTIVE: replaces the current database and paper store. Stop staff use first.
# Requires the same EXAM_SECRET_KEY as when the backup was taken.
# Usage: scripts/restore.sh <backup-dir> --yes
set -euo pipefail
cd "$(dirname "$0")/.."
SRC=${1:?backup directory required}
[ "${2:-}" = "--yes" ] || { echo "Refusing to restore without --yes (this replaces current data)"; exit 2; }
SRC=$(cd "$SRC" && pwd)
(cd "$SRC" && sha256sum -c SHA256SUMS)
docker compose stop api worker-docx web
docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS exam WITH (FORCE)" -c "CREATE DATABASE exam OWNER exam_owner"
docker compose exec -T postgres pg_restore -U postgres -d exam --exit-on-error < "$SRC/exam.pgdump"
docker compose run --rm --no-deps -T --user 0 --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER --entrypoint sh -v "$SRC:/backup:ro" worker-docx \
  -c 'find /srv/private-storage -mindepth 1 -delete && tar --numeric-owner -xpzf /backup/private-storage.tgz -C /srv/private-storage'
docker compose start api worker-docx web
echo "Restore complete from $SRC"
