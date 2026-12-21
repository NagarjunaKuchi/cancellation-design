#!/bin/bash
# Runs the service's db/*.sql scripts once, when Postgres initialises an empty data volume (the same files a person runs by hand in production).
set -euo pipefail
for f in /cancellation-db/[0-9][0-9]_*.sql; do
  echo "cancellation schema: $(basename "$f")"
  psql -v ON_ERROR_STOP=1 -q -1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$f"
done
