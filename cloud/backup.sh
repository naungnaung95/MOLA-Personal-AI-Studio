#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
mkdir -p data
file="data/$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T postgres pg_dump -U mola -Fc mola > "$file.tmp"
docker compose exec -T postgres pg_restore -l < "$file.tmp" >/dev/null
mv "$file.tmp" "$file"
echo "$file"
