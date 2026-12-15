# Local rehearsal
Use a fresh test host with Docker Compose v2, OpenSSL and port 443 available. Follow the README from cloud/. Keep .env private with mode 600. Caddy publishes only on loopback. To inspect the local CA run
```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./data-local-ca.crt
openssl x509 -in data-local-ca.crt -noout -fingerprint -sha256
curl --cacert data-local-ca.crt https://localhost/api/health
```
Verify the fingerprint against the controlled container. Trust only that test CA in an isolated browser profile. Keep certificates outside Git. Never copy the CA private key.

Register two test accounts. Bootstrap only your own verified test operator from a trusted console. First inspect the account UUID, then replace the placeholder below.
```sh
docker compose exec postgres psql -U mola -d mola
```
```sql
SELECT id,email FROM users;
BEGIN;
WITH changed AS (
 UPDATE users SET role='admin' WHERE id='<operator-uuid>' AND role='customer' RETURNING id
)
INSERT INTO audit_logs SELECT gen_random_uuid(),id,'bootstrap',id,extract(epoch from now())::bigint FROM changed;
COMMIT;
```
Refresh the operator session. Use a separate customer for the test payment.

Run sh backup.sh and sh restore-check.sh data/NAME.dump from cloud/. Schedule the first via a protected host timer after verification. Encrypt off-host copies and back up media separately. A dump alone cannot restore assets. Stop with docker compose stop. Do not remove volumes. Public DNS, TLS, least privilege, monitoring, recovery drills and deployment authorization remain launch gates.

## Daily database backup
The optional systemd units assume a root-controlled checkout under /opt/mola with root-only access to cloud/.env and cloud/data. Never run a writable checkout as root. After a successful manual backup and isolated restore, install the units from cloud/ on the approved Docker host.

```sh
sudo install -m 0644 systemd/mola-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mola-backup.timer
systemctl list-timers mola-backup.timer
sudo journalctl -u mola-backup.service
```

The timer runs at 03:00 UTC with up to ten minutes of jitter. Monitor free space, archive off-host and set a retention policy. No dumps are deleted automatically. Disable scheduling with sudo systemctl disable --now mola-backup.timer.

The maintenance service runs hourly. Inspect docker compose logs maintenance for aggregate counts. A mismatch requires pausing new work and comparing ledger records against a verified snapshot. The service only removes expired sessions. It has no media volume or provider credentials and never adjusts balances or closes invoices.

## Visual media retention
Running the updated Compose stack starts media_cleanup immediately. Review any existing data first. All image and video objects already 30 days old become eligible on startup, including portraits and proof screenshots. Review pending proofs before expiry. Check that API, renderer and cleanup use the same dedicated bucket or volume before starting. Never point tests at live R2. The worker needs delete access. Check docker compose logs media_cleanup for retries. Downloads expire at 30 days, and object deletion follows on the next successful hourly sweep. A render using a source near expiry may fail and exhaust its retries. This policy does not erase separate backups, downloaded copies or data stored by third parties.
