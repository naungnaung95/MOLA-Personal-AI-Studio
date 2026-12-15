# Private testing only
Use fictional data. Twelve-hour Secure, HttpOnly, SameSite Strict cookies require HTTPS. Writes require matching Origin and X-Mola. No cross-origin allowlist is enabled. Use Caddy as the sole trusted ingress. The in-process write limit and shared database owner are pilot constraints.

Before external access, separate database roles and secrets, restrict worker networking, cap request and render resources, review code recovery and implement stronger abuse controls, remove expired sessions and orphan objects, verify deletion and retention policies, audit dependencies and containers, scan for secrets and review logs. Keep R2 private and grant only scoped bucket access. Signed URLs are bearer credentials for 90 seconds. Do not share logs, proofs or URLs.

Recovery codes are random bearer credentials. The API stores SHA-256 digests and rotates codes on reset. Avoid logging request and response bodies. The pilot lacks verified email ownership and assisted recovery.
