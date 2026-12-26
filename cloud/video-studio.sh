#!/usr/bin/env bash
# Private MOLA video workspace. Run in the Codespace from the repository root or cloud/.
# Run "bash video-studio.sh creator" to rebuild the API and web UI without paid workers.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)/cloud"
: "${CODESPACE_NAME:?Run in GitHub Codespaces}"
export MOLA_PREVIEW="https://${CODESPACE_NAME}-8080.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
export PREVIEW_KIE=0 PREVIEW_WAVE=0
mode=${1:-start}
case "$mode" in
  live)
    case "${2:-}" in
      kie|both) : "${KIE_API_KEY:?Missing KIE_API_KEY}"; export PREVIEW_KIE=1 ;;
      wavespeed) ;;
      *) echo "Choose kie, wavespeed or both"; exit 2 ;;
    esac
    if [[ "$2" != kie ]]; then
      : "${WAVESPEED_API_KEY:?Missing WAVESPEED_API_KEY}"
      export PREVIEW_WAVE=1
    fi
    ;;
esac
# Compose can return before the gateway accepts connections. Discard partial responses.
preview_get() {
  local attempt body
  for attempt in {1..10}; do
    if body=$(curl --noproxy '*' --connect-timeout 2 --max-time 5 -fsS "http://127.0.0.1:8080$1"); then
      printf '%s' "$body"
      return 0
    fi
    if (( attempt < 10 )); then sleep 2; fi
  done
  echo "Gateway check failed for $1. Inspect docker logs --tail 20 mola-preview-gateway-1" >&2
  return 1
}
verify_creator() {
  local health html
  health=$(preview_get /api/health) || return 1
  printf '%s\n' "$health"
  html=$(preview_get /) || return 1
  [[ "$html" == *'data-creator="profiles"'* ]] || { echo "Unexpected UI on port 8080."; exit 1; }
  printf '\nCreator UI verified. Keep port 8080 private.\n%s\n' "$MOLA_PREVIEW"
}
compose() {
  docker compose --project-directory "$PWD" -p mola-preview -f - "$@" <<'YAML'
name: mola-preview
volumes:
  provider_state_v2: {}
x-runtime: &runtime
    image: mola-preview-backend:latest
    environment: &common
      MOLA_PROVIDER_DIR: /provider-state
      MOLA_CUSTOMER_WAN: "${MOLA_CUSTOMER_WAN:-0}"
      NEON_DATABASE_URL: ${NEON_DATABASE_URL:?Missing Neon URL}
      R2_ENDPOINT: ${R2_ENDPOINT:?Missing R2 endpoint}
      R2_BUCKET: mola-media
      AWS_ACCESS_KEY_ID: ${AWS_ACCESS_KEY_ID:?Missing R2 ID}
      AWS_SECRET_ACCESS_KEY: ${AWS_SECRET_ACCESS_KEY:?Missing R2 secret}
      AWS_EC2_METADATA_DISABLED: "true"
      ORIGIN: ${MOLA_PREVIEW}
      MEDIA: /media-store
      MOLA_AI_VIDEO: "0"
    volumes:
      - provider_state_v2:/provider-state
      - ./staging/launch.py:/app/preview_launch.py:ro
    command:
      - python
      - -c
      - |
        import os,sys,re
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        from preview_launch import parameters,database_url
        try:
            if ScriptDirectory.from_config(Config('alembic.ini')).get_heads()!=['004']:
                sys.exit('Unexpected migration head. No migration attempted.')
            if not re.fullmatch(r'https://[a-f0-9]{32}\.r2\.cloudflarestorage\.com/?',os.environ['R2_ENDPOINT']):
                sys.exit('Check R2_ENDPOINT.')
            db=parameters(os.environ.pop('NEON_DATABASE_URL'))
            db['application_name']='mola-preview'
            import psycopg, storage
            with psycopg.connect(**db) as conn:
                conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SET LOCAL statement_timeout = 8000")
                if conn.execute("SELECT version_num FROM public.alembic_version").fetchall() != [("004",)]:
                    sys.exit("Expected Neon revision 004")
                conn.execute("SELECT id FROM public.users LIMIT 0")
                conn.execute("SELECT progress FROM public.jobs LIMIT 0")
            storage.client().list_objects_v2(Bucket=storage.remote(), Prefix="mola-checks/", MaxKeys=1)
            print("Neon 004 and R2 checks passed", flush=True)
            os.environ['DATABASE_URL']=database_url(db)
        except Exception as exc:
            sys.exit('Preflight failed: '+type(exc).__name__)
        worker=os.environ.get('MOLA_WORKER')
        if worker:
            os.execv(sys.executable,[sys.executable,'worker.py' if worker=='render' else 'kie_worker.py'])
        os.execvp('uvicorn',['uvicorn','main:app','--host','0.0.0.0','--no-access-log'])
services:
  backend:
    <<: *runtime
    environment:
      <<: *common
      MOLA_ADMIN_FREE: "1"
      MOLA_BRIDGE_SECRET: ${MOLA_BRIDGE_SECRET:-}
      MOLA_TRIAL_OWNERS: ${MOLA_TRIAL_OWNERS:-}
      KIE_ENABLED: "${PREVIEW_KIE}"
      WAVESPEED_ENABLED: "${PREVIEW_WAVE}"
      WAVESPEED_CONFIGURED: "${PREVIEW_WAVE}"
    healthcheck:
      test: ["CMD","python","-c","import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health',timeout=8)"]
      interval: 10s
      timeout: 10s
      retries: 6
      start_period: 30s
  render_worker:
    <<: *runtime
    environment:
      <<: *common
      MOLA_WORKER: render
    depends_on:
      backend: {condition: service_healthy}
  kie_worker:
    <<: *runtime
    profiles: [kie]
    environment:
      <<: *common
      MOLA_WORKER: wan
      KIE_ENABLED: "1"
      KIE_API_KEY: ${KIE_API_KEY:-}
    depends_on:
      backend: {condition: service_healthy}
  wavespeed_worker:
    <<: *runtime
    profiles: [wavespeed]
    environment:
      <<: *common
      MOLA_WORKER: wan
      WAN_PROVIDER: wavespeed
      WAVESPEED_ENABLED: "1"
      WAVESPEED_API_KEY: ${WAVESPEED_API_KEY:-}
    depends_on:
      backend: {condition: service_healthy}
  frontend:
    image: mola-preview-frontend:latest
    healthcheck:
      test: ["CMD","node","-e","fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1))"]
      interval: 10s
      timeout: 8s
      retries: 8
  gateway:
    image: caddy:2-alpine
    environment:
      SITE: ":8080"
    ports: ["127.0.0.1:8080:8080"]
    volumes: ["./Caddyfile:/etc/caddy/Caddyfile:ro"]
    depends_on:
      backend: {condition: service_healthy}
      frontend: {condition: service_healthy}
YAML
}
# Build each image once. No running service is touched if either build fails.
prepare_images() (
  set -euo pipefail
  options=(--load)
  if [[ "${MOLA_FRESH_BUILD:-0}" == 1 ]]; then
    builder="mola-repair-$-$RANDOM"
    docker buildx create --driver docker-container --name "$builder" >/dev/null
    trap 'docker buildx rm "$builder" >/dev/null || true' EXIT
    options+=(--builder "$builder" --pull --no-cache)
  fi
  docker buildx build "${options[@]}" -t mola-preview-backend:latest ./api
  docker buildx build "${options[@]}" -t mola-preview-frontend:latest ./web
  docker run --pull=never --rm --network none mola-preview-backend:latest python -c \
    'import billing, os, provider_panel; assert os.access("/provider-state", os.W_OK)'
  docker run --pull=never --rm --network none mola-preview-frontend:latest node -e \
    'require("fs").accessSync(".next/BUILD_ID")'
  docker image inspect caddy:2-alpine >/dev/null 2>&1 || docker pull caddy:2-alpine
)
case "$mode" in
start|live)
  profiles=()
  if [[ "$mode" == live ]]; then
    echo "Enabled workers can submit queued jobs and bill your provider account."
    read -r -p "Enable paid $2 generation? Type ENABLE: " answer
    [[ "$answer" == ENABLE ]] || exit 1
    if [[ "$PREVIEW_KIE" == 1 ]]; then profiles+=(--profile kie); fi
    if [[ "$PREVIEW_WAVE" == 1 ]]; then profiles+=(--profile wavespeed); fi
  fi
  compose config --quiet
  prepare_images
  # Discard only stopped preview gateways whose Docker writable layer may be lost.
  compose rm -f gateway
  compose --profile "*" stop -t 120 kie_worker wavespeed_worker
  # Keep disabled workers out of the resulting preview, including their keys.
  compose --profile "*" rm -f kie_worker wavespeed_worker
  compose "${profiles[@]}" up --no-build --pull never -d --wait --wait-timeout 180 || {
    compose ps -a
    compose logs --tail 12 backend
    exit 1
  }
  preview_get /api/health
  preview_get / >/dev/null
  printf '\nPreview ready. Keep port 8080 Private.\n%s\n' "$MOLA_PREVIEW"
  ;;
creator)
  # Refresh API and UI together. Never launch, stop or remove paid workers.
  running=$(docker ps --filter label=com.docker.compose.project=mola-preview --format '{{.Label "com.docker.compose.service"}}')
  if grep -Eq '^(kie_worker|wavespeed_worker)$' <<<"$running"; then
    echo "Paid workers are running. Finish active jobs before rebuilding with the original live mode."
    exit 1
  fi
  compose config --quiet
  prepare_images
  # Discard only stopped preview gateways whose Docker writable layer may be lost.
  compose rm -f gateway
  compose up --no-build --pull never -d --wait --wait-timeout 180 backend frontend gateway render_worker
  verify_creator
  ;;
gateway)
  # A Codespace restart can leave Caddy with an unusable writable layer.
  # Do not start, stop or reconfigure any application or provider service.
  export COMPOSE_REMOVE_ORPHANS=false
  for service in backend frontend; do
    name="mola-preview-$service-1"
    if [[ $(docker inspect --format '{{.State.Health.Status}}' "$name") != healthy ]]; then
      echo "$name is not healthy. Check its status before repairing the gateway." >&2
      exit 1
    fi
  done
  [[ -f Caddyfile ]] || { echo "Missing cloud/Caddyfile"; exit 1; }
  compose config --quiet
  docker image inspect caddy:2-alpine >/dev/null 2>&1 || docker pull caddy:2-alpine
  compose rm -f gateway
  compose up -d --no-deps --no-build --pull never gateway
  verify_creator
  ;;
verify)
  verify_creator
  ;;
admin)
  # Only the authenticated first account can be promoted. No password in arguments.
  id=$(compose ps -q backend)
  test -n "$id" || { echo "Start preview first."; exit 1; }
  docker exec -it "$id" python -c '
import os,getpass,sys
from preview_launch import parameters,database_url
os.environ["DATABASE_URL"]=database_url(parameters(os.environ.pop("NEON_DATABASE_URL")))
from main import check_password
from db import transaction
email=input("Registered email: ").strip().lower()
password=getpass.getpass("MOLA password: ")
with transaction() as db:
    row=db.one("SELECT id,password FROM users WHERE email=:e AND suspended=0",e=email)
    try:
        check_password(row,password)
    except Exception:
        sys.exit("Authentication failed. No change.")
    if input("Promote this account to admin? Type YES: ")!="YES":
        sys.exit("Cancelled.")
    result=db.run("UPDATE users SET role=:r WHERE id=:i AND suspended=0 AND password=:p AND (SELECT count(*) FROM users)=1",r="admin",i=row["id"],p=row["password"])
    if result.rowcount!=1:
        sys.exit("First-account check failed. No change.")
print("Admin verified. Sign in again.")
'
  ;;
status) compose --profile "*" ps -a ;;
stop) compose --profile "*" down -t 120 ;;
*) echo 'Usage: bash video-studio.sh [gateway|verify|creator|start|live kie|live wavespeed|live both|status|admin|stop]'; exit 2 ;;
esac
