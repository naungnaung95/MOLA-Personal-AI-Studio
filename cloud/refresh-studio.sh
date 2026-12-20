#!/usr/bin/env bash
# Refresh the running MOLA web UI only, preserving backend, workers and data.
set -euo pipefail
cd "$(dirname "$0")"
project=${1:-}
if [[ -z "$project" ]]; then
  running=$(docker ps --filter label=com.docker.compose.service=frontend --format '{{.Label "com.docker.compose.project"}}')
  mapfile -t apps < <(printf '%s\n' "$running" | grep -Ex 'mola-preview|mola-cloud' | sort -u)
  if (( ${#apps[@]} == 0 )) && [[ -n "${CODESPACE_NAME:-}" ]]; then
    known=$(docker ps -a --filter label=com.docker.compose.service=frontend --format '{{.Label "com.docker.compose.project"}}')
    if [[ -z "$known" || "$known" == mola-preview ]]; then
      project=mola-preview
    else
      echo "No running MOLA frontend. Found stopped or other projects: $known. For a private preview pass mola-preview." >&2
      exit 1
    fi
  elif (( ${#apps[@]} != 1 )); then
    echo "Expected one running MOLA frontend. Check docker ps. For two stacks, pass mola-preview or mola-cloud." >&2
    exit 1
  else
    project=${apps[0]}
  fi
fi
case "$project" in
  mola-preview|mola-cloud) ;;
  *) echo "Unknown workspace. No changes made." >&2; exit 1 ;;
esac
frontend_id(){
  docker ps --filter "label=com.docker.compose.project=$project" --filter label=com.docker.compose.service=frontend --format '{{.ID}}'
}
if [[ "$project" == mola-preview && -n "${CODESPACE_NAME:-}" ]]; then
  for service in backend frontend gateway; do
    id=$(docker ps --filter label=com.docker.compose.project=mola-preview --filter "label=com.docker.compose.service=$service" --format '{{.ID}}')
    if [[ -z "$id" ]]; then
      echo "Preview $service is offline. Starting the private UI and API only."
      exec bash ./video-studio.sh studio
    fi
  done
fi
old=$(frontend_id)
[[ -n "$old" && "$old" != *$'\n'* ]] || { echo "No unique running frontend for $project"; exit 1; }
# Only the web container is defined here. No provider keys or database password required.
restart=no
if [[ "$project" == mola-cloud ]]; then restart=unless-stopped; fi
echo "Updating $project frontend from $(git rev-parse --short HEAD)"
docker compose -p "$project" --project-directory "$PWD" -f - up -d --no-deps --build --wait --wait-timeout 150 frontend <<YAML
services:
  frontend:
    build: ./web
    restart: "$restart"
    healthcheck:
      test: ["CMD","node","-e","fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 8s
      retries: 16
YAML
docker exec "$(frontend_id)" node -e '
fetch("http://127.0.0.1:3000/").then(r=>r.text()).then(html=>{
 if(!html.includes("data-mola-ui=\"studio-pro\""))process.exit(1)
})'
if [[ "$project" == mola-preview ]]; then
  html=$(curl --max-time 10 --retry 4 --retry-all-errors -fsS http://127.0.0.1:8080/)
  [[ "$html" == *'data-mola-ui="studio-pro"'* ]] || { echo "Port 8080 is serving a different UI."; exit 1; }
  echo "Studio Pro verified on port 8080. Keep it private."
else
  echo "Studio Pro verified in the mola-cloud frontend."
fi
