#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
project=mola-production
if [[ ${1:-} == detect ]]; then
  docker compose version
  docker ps --format '{{.Names}} {{.Image}} {{.Networks}}' | grep -i 'cloudflared' || echo "No matching Docker connector found"
  if command -v systemctl >/dev/null && systemctl is-active --quiet cloudflared; then
    echo "cloudflared system service active"
  fi
  if [[ -f .env.production ]]; then echo "Production config present"; else echo "Production config not set"; fi
  exit 0
fi
dc() {
  docker compose --project-directory "$PWD" -p "$project" --env-file .env.production -f compose.production.yaml "$@"
}
# Keep emergency tunnel shutdown independent of the credentials file.
if [[ ${1:-} == offline ]]; then
  for origin in host_origin docker_origin; do
    id=$(docker ps -q --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.service=$origin")
    if [[ -n "$id" ]]; then docker stop "$id"; fi
  done
  exit
fi
[[ -f .env.production && ! -L .env.production && $(stat -c %a .env.production) == 600 ]] ||
  { echo 'Set up cloud/.env.production with chmod 600 on the production host.' >&2; exit 1; }
while IFS='=' read -r key rest; do
  if [[ $key == PROD_* ]]; then unset "$key"; fi
done < production/.env.example
unset COMPOSE_PROFILES COMPOSE_REMOVE_ORPHANS
dc --profile host-origin --profile docker-origin --profile cleanup config -q
verify(){
  dc exec -T backend python - <<'PY'
import http.client
import os
for path, token in [("/", ""),("/api/health","invalid")]:
    c = http.client.HTTPConnection("gateway",8080,timeout=10)
    c.request("GET",path,headers={"Host": os.environ["PROD_HOST"], "Cf-Access-Jwt-Assertion":token})
    if c.getresponse().status != 403:
        raise SystemExit("Origin access check failed")
    c.close()
for service, path in [("backend:8000","/api/health"),("frontend:3000","/")]:
    c = http.client.HTTPConnection(service,timeout=10)
    c.request("GET",path)
    if c.getresponse().status != 200:
        raise SystemExit("Internal health check failed")
    c.close()
print("Internal app healthy. Missing and invalid Access assertions denied.")
PY
}
case "${1:-}" in
  check)
    dc build preflight frontend access
    dc run --rm --no-deps preflight check
    ;;
  init)
    read -rp "Create revision 004 in an EMPTY production database? Type INITIALIZE: " answer
    [[ $answer == INITIALIZE ]] || exit 1
    dc run --rm --no-deps --build preflight init
    ;;
  start)
    dc build
    dc run --rm --no-deps preflight ready
    dc up -d --no-build --wait --wait-timeout 240
    verify
    ;;
  admin) dc exec backend python /app/production.py admin ;;
  verify) verify ;;
  publish-host|publish-docker)
    if [[ $1 == publish-docker ]]; then
      network=${2:?Supply the user-defined bridge network of the existing cloudflared container}
      [[ $network =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ && $network != bridge && $network != mola-production_* ]]
      [[ $(docker network inspect -f '{{.Driver}}' "$network") == bridge ]]
    fi
    verify
    read -rp "Confirm an owner-only Access policy and the existing tunnel route. Type PUBLISH: " answer
    [[ $answer == PUBLISH ]] || exit 1
    bash ./production.sh offline
    if [[ $1 == publish-host ]]; then
      dc --profile host-origin up -d --no-deps host_origin
      echo "Cloudflared host service origin: http://127.0.0.1:18080"
    else
      dc --profile docker-origin up -d --force-recreate --no-deps docker_origin
      id=$(dc --profile docker-origin ps -q docker_origin)
      docker network connect --alias mola-origin "$network" "$id"
      echo "Cloudflared Docker origin: http://mola-origin:8080"
    fi
    ;;
  cleanup)
    read -rp "Delete expired media and receipts after 30 days? Type CLEANUP: " answer
    [[ $answer == CLEANUP ]] || exit 1
    dc --profile cleanup up -d --build --no-deps media_cleanup
    ;;
  status) dc --profile '*' ps -a ;;
  *) echo "Usage: bash cloud/production.sh detect|check|init|start|verify|admin|publish-host|publish-docker NETWORK|offline|cleanup|status"; exit 2 ;;
esac
