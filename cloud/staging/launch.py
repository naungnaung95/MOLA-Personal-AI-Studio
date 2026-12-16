"""Container-only launcher for the private staging stack."""
import logging
import os
import re
import sys

from neon_check import parameters


def settings(env):
    host = env["STAGING_HOST"]
    if not re.fullmatch(r"staging\.(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", host):
        raise ValueError("Use staging.<domain>")
    if env["R2_BUCKET"] != "mola-media":
        raise ValueError("Unexpected staging bucket")
    if not re.fullmatch(r"https://[a-f0-9]{32}\.r2\.cloudflarestorage\.com/?", env["R2_ENDPOINT"]):
        raise ValueError("Invalid R2 endpoint")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", env["AWS_ACCESS_KEY_ID"]):
        raise ValueError("Invalid R2 access key format")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", env["AWS_SECRET_ACCESS_KEY"]):
        raise ValueError("Invalid R2 secret format")
    db = parameters(env["NEON_DATABASE_URL"])
    db["application_name"] = "mola-staging"
    return "https://" + host, db


def database_url(db):
    from sqlalchemy import URL
    options = dict(db)
    url = URL.create("postgresql+psycopg", username=options.pop("user"),
                     password=options.pop("password"), host=options.pop("host"),
                     port=options.pop("port"), database=options.pop("dbname"),
                     query={k: str(v) for k, v in options.items()})
    return url.render_as_string(hide_password=False)


def preflight(db):
    import psycopg
    import storage
    with psycopg.connect(**db) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '8s'")
        if conn.execute("SELECT version_num FROM public.alembic_version").fetchall() != [("003",)]:
            raise SystemExit("Staging requires revision 003. No migration attempted.")
        conn.execute("SELECT id FROM public.users LIMIT 0")
    print("Neon read-only schema check passed.", flush=True)
    storage.client().list_objects_v2(Bucket=storage.remote(), Prefix="mola-checks/", MaxKeys=1)
    print("R2 list check passed. No objects changed.", flush=True)


def main(mode):
    origin, db = settings(os.environ)
    if mode == "check":
        logging.disable(logging.CRITICAL)
        preflight(db)
        return
    commands = {
        "api": ["-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--no-access-log",
                "--forwarded-allow-ips=*"],
        "render": ["worker.py"], "cleanup": ["retention.py"], "maintenance": ["maintenance.py"],
    }
    os.environ.pop("NEON_DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url(db)
    os.environ["ORIGIN"] = origin
    if mode == "maintenance":
        for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ENDPOINT", "R2_BUCKET"):
            os.environ.pop(name)
    os.execv(sys.executable, [sys.executable, *commands[mode]])


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception:
        raise SystemExit("Staging startup failed. Check host, Neon and R2 settings privately.") from None
