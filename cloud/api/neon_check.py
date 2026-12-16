"""Read-only connectivity check for the staging environment."""
import logging
import os
import re
from urllib.parse import unquote, urlsplit, parse_qsl


def parameters(value):
    if not value or any(c.isspace() for c in value):
        raise ValueError()
    url = urlsplit(value)
    if (url.scheme != "postgresql" or url.fragment or url.port not in (None, 5432)
            or not url.username or not url.password or not re.fullmatch(r"/[\w-]+", url.path)
            or not re.fullmatch(r"ep-[a-z0-9-]+(?:\.[a-z0-9-]+)+\.neon\.tech", url.hostname or "")):
        raise ValueError()
    if url.hostname.split(".")[0].endswith("-pooler"):
        raise ValueError()
    allowed = {"sslmode": ("require", "verify-full"), "channel_binding": ("require",)}
    pairs = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
    if len(dict(pairs)) != len(pairs) or any(v not in allowed.get(k, ()) for k, v in pairs):
        raise ValueError()
    return dict(host=url.hostname, port=5432, dbname=url.path[1:], user=unquote(url.username),
                password=unquote(url.password), connect_timeout=15, sslmode="verify-full",
                sslrootcert="system", channel_binding="require", application_name="mola-staging-check")


def verify(conn):
    with conn.transaction():
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '8s'")
        result = conn.execute("""SELECT 1, current_setting('transaction_read_only'),
            to_regclass('public.alembic_version') IS NOT NULL""").fetchone()
        if not result or result[:2] != (1, "on"):
            raise RuntimeError()
        return result[2]


def main():
    logging.disable(logging.CRITICAL)
    try:
        settings = parameters(os.getenv("NEON_DATABASE_URL"))
    except ValueError:
        return "Check NEON_DATABASE_URL in mola-staging. Copy the direct PostgreSQL URL with pooling off."
    try:
        import psycopg
        with psycopg.connect(**settings) as conn:
            migrated = verify(conn)
    except Exception as exc:
        return {"28P01": "Authentication failed. Check the staging role and password.",
                "3D000": "Database unavailable. Check the selected staging database.",
                "42501": "The role lacks permission for the staging check."}.get(
                    getattr(exc, "sqlstate", None),
                    "Database check failed. Check the endpoint, TLS, role and network access.")
    print("Encrypted read-only query passed.")
    print("Migration table detected." if migrated else "No migration table detected. No changes made.")
    return None


if __name__ == "__main__":
    raise SystemExit(main())
