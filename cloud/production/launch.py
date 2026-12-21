"""Private production bootstrap. Never emit connection details."""
import hashlib
import logging
import os
import re
import ssl
import sys
from urllib.parse import unquote, urlsplit

# Pinned from the read/write endpoint of the production branch, not mola-staging.
ENDPOINT = "7ee3fb8d56418536076be87a83c25de5e0fbc70a6f78060126f525ba44043905"
REVISION = "004"


def settings(env):
    site = env["PROD_HOST"]
    if (len(site) > 253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", site)
            or site.startswith("staging.") or site.endswith(".app.github.dev")):
        raise ValueError("Invalid production domain")
    if not re.fullmatch(r"mola-prod-[a-z0-9][a-z0-9-]{0,51}[a-z0-9]", env["R2_BUCKET"]):
        raise ValueError("Use a dedicated mola-prod- bucket")
    if not re.fullmatch(r"https://[0-9a-f]{32}\.r2\.cloudflarestorage\.com/?", env["R2_ENDPOINT"]):
        raise ValueError("Invalid R2 account endpoint")
    url = urlsplit(env["PROD_DATABASE_URL"])
    if (url.scheme != "postgresql" or not url.username or not url.password or url.fragment
            or url.port not in (5432,None) or url.path != "/neondb" or not url.hostname
            or hashlib.sha256(url.hostname.encode()).hexdigest() != ENDPOINT):
        raise ValueError("Use the production direct URL")
    # Rebuild all connection options; never forward untrusted URI parameters.
    return "https://" + site, dict(host=url.hostname, user=unquote(url.username),
        password=unquote(url.password), port=5432, dbname="neondb", sslmode="verify-full",
        sslrootcert=ssl.get_default_verify_paths().cafile or "system", channel_binding="require",
        connect_timeout=15, application_name="mola-production")


def inspect(conn):
    conn.execute("SET TRANSACTION READ ONLY")
    conn.execute("SET LOCAL statement_timeout = '10s'")
    if not conn.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0]:
        if conn.execute("SELECT 1 FROM information_schema.tables WHERE table_schema='public' LIMIT 1").fetchone():
            raise SystemExit("Unversioned nonempty database. Stopping.")
        return "empty"
    if conn.execute("SELECT version_num FROM public.alembic_version").fetchall() != [(REVISION,)]:
        raise SystemExit("Unexpected database revision. No automatic upgrade.")
    conn.execute("SELECT recovery_hash FROM public.users LIMIT 0")
    conn.execute("SELECT progress FROM public.jobs LIMIT 0")
    conn.execute("SELECT reference FROM public.manual_transactions LIMIT 0")
    return "ready"


def main(mode):
    import psycopg
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from staging_launch import database_url
    import storage
    origin, params = settings(os.environ)
    os.environ.pop("PROD_DATABASE_URL")
    os.environ.update(ORIGIN=origin,DATABASE_URL=database_url(params))
    cfg = Config("alembic.ini")
    if ScriptDirectory.from_config(cfg).get_heads() != [REVISION]:
        raise SystemExit("Unexpected migration head.")
    if mode == "admin":
        import getpass
        from main import check_password, audit
        from db import transaction
        email = input("Owner account email: ").strip().lower()
        password = getpass.getpass("MOLA account password: ")
        with transaction() as db:
            db.run("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE")
            owner = db.one("""SELECT id,password FROM users WHERE email=:e AND suspended=0
                AND role='customer' AND (SELECT count(*) FROM users)=1""", e=email)
            if not owner:
                raise SystemExit("Expected exactly one active owner account.")
            check_password(owner, password)
            db.run("UPDATE users SET role='admin' WHERE id=:i", i=owner["id"])
            audit(db, owner, "bootstrap production admin", owner["id"])
        print("Owner promoted. Sign in again.")
        return
    if mode in ("check","init","ready"):
        logging.disable(logging.CRITICAL)
        with psycopg.connect(**params) as conn:
            state = inspect(conn)
        storage.client().list_objects_v2(Bucket=storage.remote(), MaxKeys=1)
        if state == "empty" and mode == "init":
            from alembic import command
            command.upgrade(cfg, REVISION)
            with psycopg.connect(**params) as conn:
                state = inspect(conn)
        print("Production database:",state,"| R2 list passed", flush=True)
        if state != "ready" and mode != "check":
            raise SystemExit("Initialize the empty production database first.")
        return
    commands = {"api":["-m","uvicorn","main:app","--host","0.0.0.0","--no-access-log"],
                "render":["worker.py"],"maintenance":["maintenance.py"],"cleanup":["retention.py"]}
    os.execv(sys.executable,[sys.executable,*commands[mode]])


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        raise SystemExit("Production preflight failed: "+type(exc).__name__+
                         ". Check hostname, direct Neon URL and dedicated R2 settings privately.") from None
