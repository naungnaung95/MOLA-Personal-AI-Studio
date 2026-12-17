# MOLA database backups

From cloud/ run `bash backup/enable.sh` on the running stack. The script
requires the Docker Compose plugin, Python 3 and OpenSSL. Configure a private
R2 bucket using the existing R2_ENDPOINT, R2_BUCKET, AWS_ACCESS_KEY_ID and
AWS_SECRET_ACCESS_KEY settings. Allow list, read, write and delete. Reserve
mola-backups/postgres/v1/ for this database only. Check for conflicting
bucket lifecycle rules. Each environment needs a distinct bucket.

The first run creates BACKUP_KEY_HEX in cloud/.env if absent. Save it in a
password manager outside Codespaces. Restore that same key before enabling on
a replacement host. Never paste the key or full Compose configuration into
logs or chat. Keep the bucket and key private.

The service dumps PostgreSQL immediately and hourly while running. Each archive
is compressed, encrypted with AES-256-GCM and read back for verification.
After verification the service deletes matching archives whose R2 modification
time is more than 10 days old. Failed runs retry in five minutes. Restarts can
create extra copies. Pausing Codespaces pauses both backups and expiration.
The dump is held in memory in multiple copies. Size the host accordingly.
Images and video files are excluded. Check health with
`docker compose --profile backups ps backup`. Use the backups profile when
recreating the stack. To pause, run `docker compose --profile backups stop backup`.

## Test recovery

Use the full verified object name from the logs. Run these commands in cloud/
with the same backup key and bucket. This creates a separate test database.
Use a unique unused test name and remove the test database after inspection.

```bash
set -eo pipefail
read -r -p "Archive object name: " archive
checkdb="restore_check_$(date +%s)"
docker compose exec -T postgres createdb -U mola "$checkdb"
docker compose --profile backups run --rm -T --no-deps backup read "$archive" |
  docker compose exec -T postgres pg_restore --exit-on-error --no-owner -U mola -d "$checkdb"
docker compose exec -T postgres psql -U mola -d "$checkdb" -c 'SELECT count(*) FROM users'
echo "Test database $checkdb"
```

Check wallet and transaction records before considering a production restore.
Read-back checks alone do not prove a database can be restored.
