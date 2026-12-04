#!/bin/bash
# Idempotent: creates (or re-keys) the read-only login Superset uses. It inherits cs_reporting, which can read the v_* views only.
set -euo pipefail
until pg_isready -q; do sleep 1; done
psql -v ON_ERROR_STOP=1 -v pw="$RO_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE superset_ro LOGIN PASSWORD %L IN ROLE cs_reporting', :'pw')
 WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'superset_ro') \gexec
SELECT format('ALTER ROLE superset_ro PASSWORD %L', :'pw') \gexec
ALTER ROLE superset_ro SET statement_timeout = '60s';
ALTER ROLE superset_ro CONNECTION LIMIT 10;
SQL
echo "superset_ro ready"
