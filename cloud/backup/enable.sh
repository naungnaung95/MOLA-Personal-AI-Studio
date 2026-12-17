#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f .env || { echo "Missing cloud/.env"; exit 1; }
docker compose exec -T postgres pg_isready -U mola -d mola
if ! grep -qE '^[[:space:]]*(export[[:space:]]+)?BACKUP_KEY_HEX[[:space:]]*=' .env && [[ -z ${BACKUP_KEY_HEX:-} ]]; then
    key=$(openssl rand -hex 32)
    chmod 600 .env
    printf '\nBACKUP_KEY_HEX=%s\n' "$key" >> .env
    unset key
    echo "New key saved in cloud/.env. Store a private copy outside this Codespace."
fi
docker compose --profile backups config --format json | python3 -c '
import json, re, sys
env = json.load(sys.stdin)["services"]["backup"]["environment"]
for name in ("AWS_ACCESS_KEY_ID","AWS_SECRET_ACCESS_KEY","R2_BUCKET","R2_ENDPOINT"):
    if not env.get(name):
        sys.exit("Missing " + name)
if not re.fullmatch("[0-9a-fA-F]{64}", env.get("BACKUP_KEY_HEX") or ""):
    sys.exit("Provide the original 64-digit hexadecimal BACKUP_KEY_HEX")
'
docker compose --profile backups up -d --no-deps --build --wait --wait-timeout 360 backup
docker compose --profile backups logs --tail=5 backup
