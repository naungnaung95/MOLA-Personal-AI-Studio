"""Read-only connectivity check for the staging environment."""
import hashlib
import logging
import os
import re
import ssl
from urllib.parse import unquote, urlsplit, parse_qsl


# SHA-256 of the verified lowercase direct mola-staging compute hostname.
# Reconfirm the branch in Neon before replacing this pin after a compute change.
STAGING_HOST_SHA256 = "5f314a9e810c9c5a44e086bddf9b26333d96ad31e3edd837c752e758496cf682"


class UrlError(ValueError):
    """Only fixed, credential-free messages may be displayed."""


def parameters(value):
    if not value or not value.strip():
        raise UrlError("Missing NEON_DATABASE_URL in the mola-staging environment.")
    value = value.strip()
    # Accept a copied Neon psql example as text only. Never run shell input.
    wrapper = re.fullmatch(r"""(?:psql[ \t]+)?(['"])(postgresql://[^'"\s]+)\1""", value)
    if wrapper:
        value = wrapper.group(2)
    if not value.startswith("postgresql://") or any(c.isspace() or c in "'\"" for c in value):
        raise UrlError("Copy one postgresql:// URL without variable names, flags or line breaks.")
    url = urlsplit(value)
    if url.fragment or url.port not in (None, 5432) or not re.fullmatch(r"/[\w-]+", url.path):
        raise UrlError("Check the database path and port. Use /neondb and the default port.")
    if not url.username or not url.password:
        raise UrlError("Copy the full URL including the role and password.")
    if not re.fullmatch(r"ep-[a-z0-9-]+(?:\.[a-z0-9-]+)+\.neon\.tech", url.hostname or ""):
        raise UrlError("Select the direct Neon endpoint for mola-staging.")
    endpoint, suffix = url.hostname.split(".", 1)
    host = endpoint.removesuffix("-pooler") + "." + suffix
    if hashlib.sha256(host.encode("ascii")).hexdigest() != STAGING_HOST_SHA256:
        raise UrlError("Unexpected Neon endpoint. Check the mola-staging branch and compute.")
    if url.path != "/neondb":
        raise UrlError("Select the neondb database on mola-staging.")
    allowed = {"sslmode": ("require", "verify-full"), "channel_binding": ("require",)}
    try:
        pairs = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise UrlError("Malformed query options. Copy the original Neon connection string.") from None
    if len(dict(pairs)) != len(pairs) or any(v not in allowed.get(k, ()) for k, v in pairs):
        raise UrlError("Duplicate or unsupported URL options. Use only sslmode=require and channel_binding=require.")
    return dict(host=host, port=5432, dbname=url.path[1:], user=unquote(url.username),
                password=unquote(url.password), connect_timeout=15, sslmode="verify-full",
                sslrootcert=ssl.get_default_verify_paths().cafile or "system", channel_binding="require", application_name="mola-staging-check")


def verify(conn):
    with conn.transaction():
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '8s'")
        result = conn.execute("""SELECT 1, current_setting('transaction_read_only'),
            to_regclass('public.alembic_version') IS NOT NULL""").fetchone()
        if not result or result[:2] != (1, "on"):
            raise RuntimeError()
        return result[2]


def failure_message(exc, stage):
    """Use only fixed messages. Driver errors can contain connection details."""
    state = getattr(exc, "sqlstate", None)
    known = {
        "28P01": "Authentication failed. Check the staging role and password.",
        "28000": "Staging login rejected. Check the role and access rules.",
        "3D000": "Database unavailable. Check the selected staging database.",
        "42501": "The role lacks permission for the staging check.",
        "57014": "Staging query canceled or timed out.",
    }
    if state in known:
        return known[state]
    if stage == "driver":
        return "PostgreSQL driver could not be loaded."
    if stage == "query":
        return "Connected to staging but the read-only query or transaction failed."
    # libpq connection errors can arrive without a SQLSTATE.
    detail = str(exc).lower()
    for patterns, message in (
        (("password authentication failed", "authentication failed", "no password supplied"), known["28P01"]),
        (("channel binding", "channel_binding"), "Channel binding failed. Check client and endpoint support."),
        (("certificate", "sslrootcert"), "TLS certificate validation failed. Check the runner CA bundle."),
        (("ssl error", "tls handshake", "ssl connection"), "TLS negotiation failed."),
        (("translate host", "resolve host", "getaddrinfo", "name resolution"), "DNS lookup failed for staging."),
        (("timeout", "timed out"), "Staging connection timed out."),
        (("connection refused", "network is unreachable", "no route to host"), "Runner cannot reach staging."),
        (("ip address is not allowed", "not in the allowlist"), "Staging network policy rejected the runner."),
    ):
        if any(pattern in detail for pattern in patterns):
            return message
    return "Staging connection failed before the read-only query. Check Neon connection logs."


def main():
    logging.disable(logging.CRITICAL)
    try:
        settings = parameters(os.getenv("NEON_DATABASE_URL"))
    except UrlError as exc:
        return str(exc)
    except ValueError:
        return "Check NEON_DATABASE_URL in mola-staging. Copy the direct PostgreSQL URL with pooling off."
    stage = "driver"
    try:
        import psycopg
        stage = "connect"
        with psycopg.connect(**settings) as conn:
            stage = "query"
            migrated = verify(conn)
    except Exception as exc:
        return failure_message(exc, stage)
    print("Encrypted read-only query passed.")
    print("Migration table detected." if migrated else "No migration table detected. No changes made.")
    return None


if __name__ == "__main__":
    raise SystemExit(main())
