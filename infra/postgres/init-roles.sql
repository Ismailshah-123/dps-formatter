-- Run once by a superuser at provisioning time (docker-entrypoint-initdb.d in Compose).
-- exam_owner : owns the schema, runs migrations only. Not used by the running app.
-- exam_app   : runtime role. NOSUPERUSER, NOBYPASSRLS, not a table owner => RLS always applies.
CREATE ROLE exam_owner LOGIN PASSWORD 'change-me-owner' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE exam_app   LOGIN PASSWORD 'change-me-app'   NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
CREATE DATABASE exam OWNER exam_owner;
\connect exam
GRANT USAGE ON SCHEMA public TO exam_app;
