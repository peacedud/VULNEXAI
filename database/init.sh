#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname vulnex -v pass="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE vulnex LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :'pass';
GRANT USAGE, CREATE ON SCHEMA public TO vulnex;
SQL
