#!/usr/bin/env bash
# Back up the Compose deployment: PostgreSQL (pg_dump custom format) + encrypted paper store.
# Usage: scripts/backup.sh [backup-dir]       (default ./backups/<UTC timestamp>)
# Papers are stored AES-GCM encrypted with EXAM_SECRET_KEY. Keep a copy of .env (at least
# EXAM_SECRET_KEY) somewhere safe and separate: without it restored papers cannot be read.
# Verified by the round trip in docs/OPERATIONS_RUNBOOK.md ("Backup and restore").
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=${1:-backups/$(date -u +%Y%m%dT%H%M%SZ)}
mkdir -p "$DEST"; chmod 700 "$DEST"
DEST=$(cd "$DEST" && pwd)
docker compose exec -T postgres pg_dump -U postgres -d exam -Fc > "$DEST/exam.pgdump"
# Reuse the worker image (already has the paper volume mounted) so no extra image is pulled.
docker compose run --rm --no-deps -T --user 0 --cap-add DAC_READ_SEARCH --entrypoint tar -v "$DEST:/backup" worker-docx \
  --numeric-owner -C /srv/private-storage -czf /backup/private-storage.tgz .
(cd "$DEST" && sha256sum exam.pgdump private-storage.tgz > SHA256SUMS)
chmod 600 "$DEST"/*
echo "Backup written to $DEST"
