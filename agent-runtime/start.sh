#!/bin/sh
set -eu

if [ "${EGID_WORKER_ENABLED:-false}" = "true" ]; then
  echo "Starting EGID advisory worker alongside API using the same persistent /data volume."
  python -m egid_agents.worker &
  WORKER_PID=$!
  trap 'kill "$WORKER_PID" 2>/dev/null || true' INT TERM
fi

exec uvicorn egid_agents.api:app --host 0.0.0.0 --port "${PORT:-8080}"
