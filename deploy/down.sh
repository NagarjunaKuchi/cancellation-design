#!/usr/bin/env bash
# Stops the stack. --purge also deletes the database, document and Superset volumes.
set -euo pipefail
cd "$(dirname "$0")"
export SERVICE_SRC="${SRC_DIR:-./src}/cancellation-service" UI_SRC="${SRC_DIR:-./src}/cancellation-ui"
if [ "${1:-}" = "--purge" ]; then docker compose down --volumes --remove-orphans; else docker compose down --remove-orphans; fi
