#!/bin/sh
set -eu
cd "$(dirname "$0")"
test -s "$1"
target="verify_$(date +%s)"
docker compose exec -T postgres createdb -U mola "$target"
docker compose exec -T postgres pg_restore -U mola --exit-on-error --no-owner -d "$target" < "$1"
docker compose exec -T postgres psql -U mola -d "$target" -v ON_ERROR_STOP=1 -c 'SELECT count(*) FROM users'
echo "Restored to isolated database $target. Remove after review."
