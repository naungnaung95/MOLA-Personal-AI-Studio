# Diagnostics
Run docker compose ps -a inside cloud/. Inspect docker compose logs --tail 50 migrate backend render_worker locally. Redact any sensitive values.
- 401 or 403 means check exact HTTPS origin, cookie and suspension. Sign in again after expiration.
- 409 means check duplicate reference, payment state or available credits before retrying.
- 413 or 422 means check file format, image dimensions, input limits and 500 MB quota.
- Queued jobs need a healthy worker, shared storage and free temporary space. An expired lease becomes eligible for recovery. Never reset wallet columns manually.
- If a provider times out, retain the reservation and reconcile against provider records before any new submission.
