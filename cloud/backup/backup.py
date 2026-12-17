"""Hourly, encrypted PostgreSQL archives. No application media mounts."""
import os
import re
import secrets
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIX = "mola-backups/postgres/v1/"
ARCHIVE = re.compile(re.escape(PREFIX) + r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{16}\.dump\.aes")
STAMP = Path("/tmp/mola-backup-success")
KEEP = timedelta(days=10)


def connect():
    import boto3
    from botocore.config import Config

    endpoint = os.environ["R2_ENDPOINT"].rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)?\.r2\.cloudflarestorage\.com", endpoint):
        raise ValueError("Expected an R2 account endpoint")
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_BUCKET", "PGPASSWORD"):
        if not os.environ.get(name):
            raise ValueError("Missing backup configuration")
    key = bytes.fromhex(os.environ["BACKUP_KEY_HEX"])
    if len(key) != 32:
        raise ValueError("Expected 32-byte key")
    client = boto3.client("s3", endpoint_url=endpoint, region_name="auto",
                          config=Config(request_checksum_calculation="when_required",
                                        response_checksum_validation="when_required"))
    return client, os.environ["R2_BUCKET"], AESGCM(key)


def download(client, bucket, cipher, name):
    if not ARCHIVE.fullmatch(name):
        raise ValueError("Invalid archive name")
    body = client.get_object(Bucket=bucket, Key=name)["Body"].read()
    return cipher.decrypt(body[:12], body[12:], name.encode())


def cycle(client, bucket, cipher):
    now = datetime.now(timezone.utc)
    name = PREFIX + now.strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(8) + ".dump.aes"
    dump = subprocess.check_output(["pg_dump", "-w", "-Fc"], timeout=1500)
    if not dump.startswith(b"PGDMP"):
        raise ValueError("Invalid archive")
    nonce = secrets.token_bytes(12)
    client.put_object(Bucket=bucket, Key=name, Body=nonce + cipher.encrypt(nonce, dump, name.encode()))
    if download(client, bucket, cipher, name) != dump:
        raise ValueError("Read-back failed")
    print("Verified", name)
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=PREFIX)
    cutoff = datetime.now(timezone.utc) - KEEP
    expired = [obj["Key"] for page in pages for obj in page.get("Contents", [])
               if ARCHIVE.fullmatch(obj["Key"]) and obj["Key"] != name
               and obj["LastModified"] < cutoff]
    for old in expired:
        client.delete_object(Bucket=bucket, Key=old)
    print("Expired archives:", len(expired))


def main(mode):
    if mode == "health":
        return int(not STAMP.exists() or time.time() - STAMP.stat().st_mtime > 4500)
    if mode == "read":
        sys.stdout.buffer.write(download(*connect(), sys.argv[2]))
        return 0
    if mode not in ("once", "run"):
        return 2
    STAMP.unlink(missing_ok=True)
    while True:
        start = time.monotonic()
        try:
            cycle(*connect())
            STAMP.touch()
        except Exception as exc:
            print("Backup failed:", type(exc).__name__, file=sys.stderr)
            if mode == "once":
                return 1
            time.sleep(300)
            continue
        if mode == "once":
            return 0
        time.sleep(max(0, 3600 - (time.monotonic() - start)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
