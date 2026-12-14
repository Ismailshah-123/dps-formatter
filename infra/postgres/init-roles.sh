#!/bin/sh
set -eu
: "${POSTGRES_OWNER_PASSWORD:?POSTGRES_OWNER_PASSWORD is required}"
: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD is required}"

# The official Postgres image runs this script as the bootstrap superuser.
# Passwords are passed as psql variables, never interpolated by the shell.
psql --username "$POSTGRES_USER" --dbname postgres \
  --set=owner_password="$POSTGRES_OWNER_PASSWORD" \
  --set=app_password="$POSTGRES_APP_PASSWORD" <<'SQL'
CREATE ROLE exam_owner LOGIN PASSWORD :'owner_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE exam_app LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE DATABASE exam OWNER exam_owner;
CREATE DATABASE exam_test OWNER exam_owner;
\connect exam
GRANT USAGE ON SCHEMA public TO exam_app;
SQL
