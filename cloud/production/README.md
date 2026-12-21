# MOLA private production rollout

This stack serves the Studio behind Cloudflare Access on a dedicated Linux Docker host. It intentionally keeps the payment simulator, paid providers off and no public host ports. The private beta needs a separate decision about pricing and real payments. The existing Codespace stays independent.

## Host setup

Use Docker Engine with Compose v2 and Bash. Check out the reviewed release on the host. Create a dedicated Cloudflare Access self-hosted application for the exact public hostname, initially allowing only the owner's identity. Create a dedicated tunnel route to `http://gateway:8080` preserving the incoming Host header. Keep other routes and access bypass rules off this tunnel.

From the repository root, create the config once. Never commit or paste credentials into chat.

```bash
(umask 077 && set -C && cat cloud/production/.env.example > cloud/.env.production)
chmod 600 cloud/.env.production
nano cloud/.env.production
```

- PROD_HOST is a bare DNS name, such as studio.example.org.
- PROD_DATABASE_URL is the direct production Neon URL for neondb. The read/write host is pinned in launch.py. Recheck the pin with Neon after replacing the compute. No staging URL or pooled host is accepted.
- PROD_R2_BUCKET must be a new private bucket named mola-prod- followed by a unique lowercase suffix. Use its account S3 endpoint and dedicated object credentials scoped to this bucket. Do not reuse staging storage.
- PROD_ACCESS_TEAM_DOMAIN is the team hostname ending in .cloudflareaccess.com. Set PROD_ACCESS_AUD to the application audience and PROD_TUNNEL_TOKEN to the dedicated tunnel credential.
- Use single quotes around values containing literal dollar signs. Keep the file on the host outside all Docker build contexts.

## First deployment

Run each step separately from the repository root.

1. `bash cloud/production.sh check` builds images and checks the database read-only and R2 list access. Confirm the bucket is writable using a disposable object before accepting uploads. Confirm the backup and restore plan for both Neon and R2.
2. Only for an empty database, run `bash cloud/production.sh init` and type INITIALIZE. It applies revision 004. An unknown existing schema stops the process. There is no staging data import.
3. `bash cloud/production.sh start` starts the internal services and checks the UI, API and Access denial. No tunnel starts on first boot.
4. Confirm the owner-only rule, then run `bash cloud/production.sh publish` and type PUBLISH. Verify a signed-out browser is challenged by Access. Sign in through Access and register the first MOLA account. Store its recovery code privately.
5. `bash cloud/production.sh admin` checks the sole registered account's email and password locally and promotes it. Sign in again and test an upload and a local export. Keep other users excluded until verified.
6. `bash cloud/production.sh cleanup` enables the worker that deletes expired media and receipts. Confirm the 30-day retention policy before enabling. Until enabled expired media can remain in R2.

## Operations

Use `bash cloud/production.sh status` and `bash cloud/production.sh verify`. To disconnect the edge, run `bash cloud/production.sh offline`. Do this before updating or rolling back. Check out a known-good release with the same schema and rerun start, verify and publish. Never remove volumes or downgrade a database as a routine rollback. Check the public Access challenge and authenticated app again. No automatic rollback, backup provisioning, paid generation or live payment collection is included.
