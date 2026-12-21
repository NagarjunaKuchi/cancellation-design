#!/bin/bash
# Runs the service's db_scripts/nira_cancellation scripts once, when Postgres initialises an empty data volume: the same DDL, grants and seed
# files a person deploys by hand elsewhere (deploy.sh), here into schema "public" of the database this container creates, as its owner.
set -euo pipefail
cd /cancellation-db
P="psql -v ON_ERROR_STOP=1 -q --username $POSTGRES_USER --dbname $POSTGRES_DB -v dbname=$POSTGRES_DB -v schema=public -v appuser=$POSTGRES_USER -v su_user=$POSTGRES_USER"
for f in role_reporting.sql ddl.sql grants.sql dml.sql; do
  echo "cancellation schema: $f"
  $P -f "$f"
done
