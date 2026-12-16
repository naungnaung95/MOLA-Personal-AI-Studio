# MOLA private staging on Cloudflare

This configuration runs Next.js, FastAPI and the FFmpeg worker on one operator-controlled Linux Docker host. Cloudflare Access authenticates testers before a named Tunnel forwards traffic to Caddy. A separate origin service checks the signed Access application token before either UI or API requests reach MOLA. Users still sign in to MOLA. No published host ports, local PostgreSQL, migration command, paid AI provider or automatic deployment are included.

## Prepare the host

Use an isolated host with Docker Engine, Docker Compose v2, outbound Internet access, FFmpeg scratch space and a trusted administrator. Use the reviewed Git commit. Keep Docker socket access restricted. Use a domain in an active Cloudflare zone and a dedicated hostname such as `staging.example.org`. The hostname must begin with `staging.`. Keep production credentials off this host.

1. In Cloudflare Zero Trust create a self-hosted Access application for the entire staging hostname before publishing any route. Allow only named tester email addresses with an identity provider or email one-time PIN. No Bypass or Everyone rules. Record the application AUD and team domain. The gate expects an application token with a subject and email.
2. Create a dedicated remotely managed Cloudflare Tunnel. Keep its token private. Set the published hostname to the Access hostname and the HTTP service to `http://gateway:8080`. Preserve the incoming Host header. Enable Protect with Access for the same team and AUD. Do not use a Quick Tunnel. Bypass caching for this hostname and require HTTPS at the edge.
3. Check that the verified `mola-staging` Neon branch and private `mola-media` R2 bucket are dedicated to staging. If the bucket is shared with production, stop here. The worker deletes eligible media by object ID. Keep public R2 access disabled and use a bucket-scoped Object Read & Write S3 credential. Never share passwords, tokens, the environment file or logs containing private data.
4. From the repository root run the following once. The environment file stays outside all build contexts and is ignored by Git.

```sh
cd cloud
umask 077
test -e .env.staging || cp staging/.env.example .env.staging
chmod 600 .env.staging
```

Edit `.env.staging` locally. Use single quotes around each value. Unset matching exported shell variables first because shell values override the file. GitHub environment secrets are separate from Docker host settings. Do not print expanded Compose configuration or inspect container environments in shared logs.

| Name | Value |
| --- | --- |
| STAGING_HOST | Staging hostname only, no scheme, path or port |
| ACCESS_TEAM_DOMAIN | Team domain such as example.cloudflareaccess.com |
| ACCESS_AUD | 64-character application audience from Access |
| TUNNEL_TOKEN | Dedicated named tunnel token, excluding the install command |
| NEON_DATABASE_URL | Staging PostgreSQL connection string for neondb. Both host forms resolve to the pinned direct compute. Use a dedicated runtime role with needed application privileges and read access to alembic_version |
| R2_ENDPOINT | HTTPS account endpoint without the bucket or object path |
| AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY | Staging R2 S3 credential pair |

## Check privately

Run in cloud/ on the staging host. This step contacts Neon and R2. It only reads revision 003, checks access to users and lists at most one object under the probe prefix. It does not verify write grants. No tunnel or worker starts.

```sh
stage() { docker compose --env-file .env.staging -f compose.staging.yaml "$@"; }
stage --profile jobs --profile publish config -q
stage build
stage run --rm --no-deps preflight
stage up -d --wait backend frontend access gateway
sh staging/check-origin.sh
stage ps
```

Stop if any command fails. A completed preflight container with exit code zero is expected. The origin check must see 403 for both unsigned requests. Use separate staging test accounts only. The frontend and API remain unreachable from the public network at this point.

## Start only when authorized

The jobs profile starts queue processing and housekeeping immediately. Review pending jobs, account balances, backups and existing assets before running it. Images, payment proof images and videos expire after 30 days. Expired objects are deleted on the first successful hourly sweep. Audio is outside this rule. The application must keep running for sweeps to execute. Shutdown does not undo deletes. Rendering polls the queue every three seconds and may keep Neon compute active. Monitor usage on the host, Neon and R2. The signed R2 downloads are short-lived bearer URLs. Keep them private.

```sh
stage --profile jobs up -d --build render_worker maintenance media_cleanup
stage --profile publish up -d tunnel
stage --profile jobs --profile publish ps
```

Test in a signed-out private browser first. Both the root and /api/health must show Access authentication or denial. If either returns MOLA content, stop the tunnel immediately. Sign in with an allowed email, verify /api/health returns {"ok":true}, then use synthetic test data for MOLA login, a small upload and a render with test credits. Verify a second user cannot access the first user's assets. No real payments or AI calls. Check actual retention in a separate disposable environment. Never backdate staging assets for a test.

## Stop and rollback

```sh
stage --profile publish stop tunnel
stage --profile jobs --profile publish down
```

Disable the published hostname if retiring the tunnel. Keep Access in place until the route is removed. Restore the last reviewed application commit and repeat the checks before reopening. These commands do not restore data, change DNS, revoke tokens or delete Neon or R2 resources. The local Compose backup scripts target local PostgreSQL only. Plan and test independent Neon recovery and media retention before accepting real data.

[Cloudflare Access setup](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) · [Access token validation](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/)
