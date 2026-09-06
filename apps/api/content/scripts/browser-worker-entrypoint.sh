#!/usr/bin/env bash
set -euo pipefail

PROFILE_ROOT="${CONTENT_EXECUTOR_PROFILE_ROOT:-/profiles}"
READINESS_FILE="${CONTENT_BROWSER_RUNTIME_READINESS_FILE:-${PROFILE_ROOT}/.content-worker-readiness.json}"
CONTENT_BROWSER_WORKER_ID="${CONTENT_BROWSER_WORKER_ID:-content-worker-browser}"
CONTENT_BROWSER_WORKER_INSTANCE_ID="${CONTENT_BROWSER_WORKER_INSTANCE_ID:-${HOSTNAME:-content-worker-browser}-$(python -c 'import uuid; print(uuid.uuid4().hex)')}"
export CONTENT_BROWSER_WORKER_ID CONTENT_BROWSER_WORKER_INSTANCE_ID
mkdir -p "${PROFILE_ROOT}" "${PROFILE_ROOT}/.sessions"

write_readiness() {
  local tmp="${READINESS_FILE}.tmp"
  python - "${tmp}" <<'PY'
import json, os, shutil, sys, time
path = sys.argv[1]
payload = {
    "checked_at": time.time(),
    "worker_ready": True,
    "opencli_ready": bool(shutil.which(os.getenv("OPENCLI_BIN", "opencli"))),
    "chromium_ready": bool(shutil.which(os.getenv("CONTENT_BROWSER_CHROMIUM_BIN", "chromium"))),
    "xvfb_ready": bool(shutil.which("Xvfb")),
    "x11vnc_ready": bool(shutil.which("x11vnc")),
    "profile_root_writable": os.access(os.getenv("CONTENT_EXECUTOR_PROFILE_ROOT", "/profiles"), os.W_OK),
    "max_sessions": int(os.getenv("CONTENT_BROWSER_MAX_SESSIONS", "4")),
    "worker_id": os.getenv("CONTENT_BROWSER_WORKER_ID", "content-worker-browser"),
    "worker_instance_id": os.getenv("CONTENT_BROWSER_WORKER_INSTANCE_ID", ""),
}
with open(path, "w", encoding="utf-8") as fh:
    json.dump(payload, fh)
PY
  mv "${tmp}" "${READINESS_FILE}"
}

heartbeat() {
  while true; do
    write_readiness
    sleep 5
  done
}

heartbeat &
HEARTBEAT_PID=$!
trap 'kill "${HEARTBEAT_PID}" 2>/dev/null || true' EXIT TERM INT

# Account-scoped Xvfb/Chrome/x11vnc processes are started lazily by the
# platform account runtime. No unauthenticated VNC or noVNC listener exists.
exec python -c 'import asyncio, os; from app.application.task_service import task_worker_loop; asyncio.run(task_worker_loop(worker_id=os.environ["CONTENT_BROWSER_WORKER_ID"]))'
