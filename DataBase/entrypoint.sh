#!/bin/sh
# Apply migrations, then start the API.
# Set RUN_MIGRATIONS=0 to start without touching the schema (e.g. a read replica).
set -eu

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
    echo "[entrypoint] applying database migrations"
    python -m scripts.migrate
else
    echo "[entrypoint] RUN_MIGRATIONS=0, skipping migrations"
fi

exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --no-server-header
