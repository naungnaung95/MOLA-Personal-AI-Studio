#!/bin/sh
# Isolated CI rehearsal. No tunnel, application database, bucket or credentials.
set -eu
cd "$(dirname "$0")/.."
export STAGING_HOST=staging.example.org ACCESS_TEAM_DOMAIN=example.cloudflareaccess.com
export ACCESS_AUD=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
export TUNNEL_TOKEN=unused NEON_DATABASE_URL=unused R2_ENDPOINT=unused
export AWS_ACCESS_KEY_ID=unused AWS_SECRET_ACCESS_KEY=unused
stage() {
    docker compose -p "mola-ci-$$" -f compose.staging.yaml "$@"
}
trap 'stage --profile jobs --profile publish down' EXIT
stage --profile jobs --profile publish config -q
stage config --format json | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
assert set(services) == {"access","backend","frontend","gateway","preflight"}
assert all(not svc.get("ports") for svc in services.values())
for name in ("frontend","gateway","access"):
    env = services[name].get("environment", {})
    assert not set(env).intersection({"NEON_DATABASE_URL","AWS_ACCESS_KEY_ID","AWS_SECRET_ACCESS_KEY","TUNNEL_TOKEN"})
'
stage run --rm --no-deps gateway caddy validate --config /etc/caddy/Caddyfile
stage up -d --build --no-deps access gateway
# Missing assertion, forged assertion and wrong host must fail before any upstream request.
stage exec -T access python - <<'PY'
import http.client
import time
for path, host, token in (("/", "staging.example.org", ""), ("/api/health", "staging.example.org", "invalid"),
                          ("/", "other.example.org", "")):
    for attempt in range(20):
        try:
            conn = http.client.HTTPConnection("gateway", 8080, timeout=3)
            conn.request("GET", path, headers={"Host": host, "Cf-Access-Jwt-Assertion": token})
            response = conn.getresponse()
            if response.status == 403:
                break
            if response.status != 502:
                raise SystemExit(f"Unexpected gateway status {response.status}")
        except OSError:
            pass
        finally:
            conn.close()
        time.sleep(1)
    else:
        raise SystemExit("Gateway failed to deny access")
print("Gateway denied unsigned requests.")
PY

sh production/rehearse.sh
