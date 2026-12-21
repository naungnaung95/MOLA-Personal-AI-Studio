#!/bin/sh
# CI only. Use isolated containers without a tunnel or application credentials.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s production
bash -n production.sh
export PROD_HOST=studio.example.org PROD_DATABASE_URL=unused PROD_R2_BUCKET=mola-prod-example
export PROD_R2_ENDPOINT=unused PROD_AWS_ACCESS_KEY_ID=unused PROD_AWS_SECRET_ACCESS_KEY=unused
export PROD_ACCESS_TEAM_DOMAIN=example.cloudflareaccess.com PROD_ACCESS_AUD=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
prod() {
  docker compose -p "mola-check-$$" -f compose.production.yaml "$@"
}
trap 'prod --profile docker-origin down' EXIT
prod --profile host-origin --profile docker-origin --profile cleanup config -q
prod --profile docker-origin run --rm --no-deps docker_origin caddy validate --config /etc/caddy/Caddyfile
prod config --format json | python3 -c '
import json, sys
services=json.load(sys.stdin)["services"]
assert set(services)=={"preflight","backend","frontend","access","gateway","render_worker","maintenance"}
assert not any(v.get("ports") for v in services.values())
for name in ("access","gateway","frontend"):
    assert not set(services[name].get("environment",{})).intersection({"PROD_DATABASE_URL","AWS_SECRET_ACCESS_KEY","TUNNEL_TOKEN"})
'
prod run --rm --no-deps gateway caddy validate --config /etc/caddy/Caddyfile
prod --profile docker-origin up -d --build --no-deps access gateway docker_origin
prod exec -T access python - <<'PY'
import http.client
import time
for path, host, token in (("/", "studio.example.org", ""), ("/api/health", "studio.example.org", "invalid"),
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
prod exec -T gateway sh -c 'wget -S -O /dev/null --header="Host: studio.example.org" http://docker_origin:8080/ 2>&1 | grep -q "403"'
