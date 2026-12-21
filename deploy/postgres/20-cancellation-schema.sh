#!/bin/bash
# Runs the service's db_scripts/nira_cancellation scripts once, when Postgres initialises an empty data volume: the same DB, DDL, grants and
# seed files a person deploys by hand elsewhere (deploy.sh). The database and the schema are both named "cancellation" (fixed in the scripts);
# the container creates the database (POSTGRES_DB), db.sql then adds the schema. The login that owns the container is also the application login.
set -euo pipefail
[ "$POSTGRES_DB" = "cancellation" ] || { echo "POSTGRES_DB must be cancellation (the database name is fixed in the db_scripts)" >&2; exit 1; }
cd /cancellation-db
P="psql -v ON_ERROR_STOP=1 -q --username $POSTGRES_USER --dbname $POSTGRES_DB -v appuser=$POSTGRES_USER -v su_user=$POSTGRES_USER"
for f in db.sql role_reporting.sql ddl.sql grants.sql dml.sql; do
  echo "cancellation schema: $f"
  $P -f "$f"
done
