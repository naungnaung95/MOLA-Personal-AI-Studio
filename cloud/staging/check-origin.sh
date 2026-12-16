#!/bin/sh
# Run on the host after the private stack is healthy, before enabling the tunnel.
set -eu
cd "$(dirname "$0")/.."
docker compose --env-file .env.staging -f compose.staging.yaml exec -T backend python - <<'PY'
import http.client
import os
for path in ["/", "/api/health"]:
    conn = http.client.HTTPConnection("gateway", 8080, timeout=10)
    conn.request("GET", path, headers={"Host": os.environ["STAGING_HOST"]})
    if conn.getresponse().status != 403:
        raise SystemExit("Access gate did not reject an unsigned request. Leave tunnel off.")
    conn.close()
print("Unsigned UI and API requests denied.")
PY
