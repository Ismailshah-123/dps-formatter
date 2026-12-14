#!/usr/bin/env bash
# Start a throwaway local PostgreSQL 16 for tests (port 5433) if it is not running.
# Roles: exam_owner (owns schema, runs migrations) and exam_app (runtime, no BYPASSRLS).
set -euo pipefail
PGBIN=${PGBIN:-/usr/lib/postgresql/16/bin}
PGDATA=${PGDATA:-/tmp/pgdata}
if su postgres -c "$PGBIN/pg_ctl -D $PGDATA status" >/dev/null 2>&1; then exit 0; fi
setsid su postgres -c "$PGBIN/pg_ctl -D $PGDATA -o '-p 5433 -k /tmp' -l /tmp/pg.log -w start" >/dev/null 2>&1
echo "postgres started"
