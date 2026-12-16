"""Manual staging probe. Never log service errors, credentials or response data."""
import logging
import os
import re
import secrets
from contextlib import closing

import storage


def check():
    bucket = storage.remote()
    if bucket != "mola-media":
        return "Check R2_BUCKET. This test only accepts mola-media."
    if not re.fullmatch(r"https://[a-f0-9]{32}\.r2\.cloudflarestorage\.com/?",
                        os.getenv("R2_ENDPOINT", "")):
        return "Use the HTTPS R2 account endpoint without the bucket name."
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        value = os.getenv(name, "")
        if not value or value.strip() != value:
            return f"Missing or malformed {name} in mola-staging."

    key = "mola-checks/" + secrets.token_hex(24)
    body = secrets.token_bytes(32)
    try:
        client = storage.client()
        client.put_object(Bucket=bucket, Key=key, Body=body, IfNoneMatch="*")
    except Exception:
        return f"Write unconfirmed. Check credentials and bucket permissions. Inspect {key} if timed out."

    error = None
    try:
        with closing(client.get_object(Bucket=bucket, Key=key)["Body"]) as stream:
            if stream.read(33) != body:
                error = "Read data did not match."
    except Exception:
        error = "Read failed. Check object read permissions."
    finally:
        try:
            client.delete_object(Bucket=bucket, Key=key)
            try:
                client.head_object(Bucket=bucket, Key=key)
            except Exception as exc:
                status = getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
                if status != 404:
                    raise
            else:
                raise RuntimeError("Still present")
        except Exception:
            error = f"Cleanup unconfirmed. Inspect only the staging probe {key}."
    return error


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    failure = check()
    if failure:
        raise SystemExit(failure)
    print("R2 write, byte comparison, deletion and absence check passed.")
