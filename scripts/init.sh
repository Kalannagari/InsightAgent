#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -d insight -v writer="$APP_PASSWORD" -v reader="$READER_PASSWORD" <<'SQL'
CREATE ROLE app_rw LOGIN PASSWORD :'writer';
CREATE ROLE app_ro LOGIN PASSWORD :'reader';
ALTER ROLE app_ro SET statement_timeout='5s';
ALTER ROLE app_ro SET default_transaction_read_only=on;
CREATE EXTENSION vector;
CREATE SCHEMA app AUTHORIZATION app_rw;
CREATE SCHEMA shop;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMP ON DATABASE insight FROM PUBLIC;
GRANT USAGE ON SCHEMA shop TO app_ro,app_rw;
ALTER DEFAULT PRIVILEGES IN SCHEMA shop GRANT SELECT ON TABLES TO app_ro,app_rw;
SET ROLE app_rw;
\i /schema.sql
SQL
