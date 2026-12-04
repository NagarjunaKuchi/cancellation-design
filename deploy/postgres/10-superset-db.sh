#!/bin/bash
# Runs once, on first start of an empty data directory: a separate database and login for Superset's own metadata.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres -v pw="$SUPERSET_DB_PASSWORD" <<'SQL'
CREATE ROLE superset LOGIN PASSWORD :'pw';
CREATE DATABASE superset OWNER superset;
SQL
