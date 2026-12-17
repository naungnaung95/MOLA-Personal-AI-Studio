#!/usr/bin/env bash
# Restore in an isolated, disposable PostgreSQL container.
set -euo pipefail
cd "$(dirname "$0")/.."
compose=(docker compose --profile backups)
archive=$("${compose[@]}" exec -T backup python -c '
from backup import connect, PREFIX, ARCHIVE
from datetime import datetime, timezone, timedelta
client, bucket, _ = connect()
pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=PREFIX)
latest = max((o for p in pages for o in p.get("Contents", [])
              if ARCHIVE.fullmatch(o["Key"])), key=lambda o:o["LastModified"], default=None)
if latest is None:
    raise SystemExit("No backups found. Check the backup service logs.")
if datetime.now(timezone.utc) - latest["LastModified"] > timedelta(minutes=75):
    raise SystemExit("Latest backup is stale. Check the backup service logs.")
print(latest["Key"])
')
echo "Checking $archive"
sandbox=$(docker run --rm -d --network none --tmpfs /var/lib/postgresql/data \
    -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16-alpine)
[[ "$sandbox" =~ ^[a-f0-9]{64}$ ]] || exit 1
trap 'docker rm -f "$sandbox" >/dev/null' EXIT
for attempt in {1..60}; do
    if docker exec "$sandbox" pg_isready -h 127.0.0.1 -U postgres -q; then
        break
    fi
    if [[ $attempt == 60 ]]; then echo "Test database failed to start"; exit 1; fi
    sleep 1
done
"${compose[@]}" exec -T backup python backup.py read "$archive" |
    docker exec -i "$sandbox" pg_restore --exit-on-error --no-owner --no-acl -U postgres -d postgres
docker exec -i "$sandbox" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres <<'SQL'
SELECT (SELECT count(*) FROM users) AS accounts,
       (SELECT count(*) FROM wallets) AS wallets,
       (SELECT count(*) FROM wallet_transactions) AS transactions,
       (SELECT count(*) FROM payments) AS payments;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM users u LEFT JOIN wallets w ON w.owner=u.id
             WHERE w.owner IS NULL OR w.balance < 0 OR w.reserved < 0 OR w.reserved > w.balance)
  THEN RAISE EXCEPTION 'Missing wallet or invalid credit balance'; END IF;
END $$;
SQL
echo "PASS: latest backup decrypted and restored. Wallet checks passed."
