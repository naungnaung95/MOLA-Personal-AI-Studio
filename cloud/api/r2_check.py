"""Manual staging probe. Never log service errors, credentials or response data."""
import logging
import os
import re
import secrets
from contextlib import closing

import storage


def diagnostic(exc):
    """Return fixed advice only. Provider messages may contain credentials."""
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("Error")
        code = error.get("Code") if isinstance(error, dict) else None
        if code == "InvalidArgument":
            # Classify locally. The remote message itself may contain secrets.
            message = str(error.get("Message", "")).lower()
            for term, hint in (
                ("access key", "R2 rejected the access key. Verify AWS_ACCESS_KEY_ID."),
                ("credential", "R2 rejected the credential format."),
                ("checksum", "R2 rejected a checksum parameter."),
                ("if-none-match", "R2 rejected the conditional write header."),
                ("x-amz-content-sha256", "R2 rejected the payload hash."),
                ("region", "R2 rejected the signing region."),
            ):
                if term in message:
                    return hint
        advice = {
            "AccessDenied": "Access denied. Check Object Read & Write for mola-media and token restrictions.",
            "InvalidAccessKeyId": "Check the S3 Access Key ID and account endpoint.",
            "SignatureDoesNotMatch": "Signature mismatch. Check the paired S3 Secret Access Key and signing configuration.",
            "NoSuchBucket": "Bucket missing. Check the account endpoint and bucket.",
            "ExpiredToken": "Token expired. Replace the S3 credential pair.",
            "PreconditionFailed": "Conditional create failed. Leave any existing object untouched.",
            "NotImplemented": "Unsupported request feature. Check SDK compatibility.",
            "InvalidArgument": "Invalid S3 request parameter. Check SDK configuration.",
            "SlowDown": "Service throttled the request. Retry later.",
        }
        if isinstance(code, str) and code in advice:
            return advice[code]
        metadata = response.get("ResponseMetadata")
        status = metadata.get("HTTPStatusCode") if isinstance(metadata, dict) else None
        if type(status) is int and 400 <= status <= 599:
            return f"R2 returned HTTP {status}. Check account and token configuration."
    return {
        "EndpointConnectionError": "Unable to reach R2. Check the endpoint and network.",
        "SSLError": "TLS verification failed. Check the endpoint.",
        "ReadTimeoutError": "Timed out waiting for R2.",
        "ConnectTimeoutError": "R2 connection timed out.",
        "TimeoutError": "Operation timed out.",
        "ParamValidationError": "SDK parameter validation failed.",
        "NoCredentialsError": "SDK could not load the environment credentials.",
    }.get(type(exc).__name__, "Unexpected error. Review staging configuration.")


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

    access = os.environ["AWS_ACCESS_KEY_ID"]
    secret = os.environ["AWS_SECRET_ACCESS_KEY"]
    if access.lower() == os.environ["R2_ENDPOINT"].split("/")[2].split(".")[0]:
        return "AWS_ACCESS_KEY_ID contains the account ID. Use the S3 Access Key ID."
    if not re.fullmatch(r"[a-fA-F0-9]{32}", access):
        return "Check AWS_ACCESS_KEY_ID. Expected the standard R2 S3 Access Key ID."
    if not re.fullmatch(r"[a-fA-F0-9]{64}", secret):
        return "Check AWS_SECRET_ACCESS_KEY. Use the paired R2 S3 Secret Access Key."

    key = "mola-checks/" + secrets.token_hex(24)
    body = secrets.token_bytes(32)
    try:
        client = storage.client()
    except Exception as exc:
        return "Client setup failed. " + diagnostic(exc)
    try:
        listing = client.list_objects_v2(Bucket=bucket, Prefix=key, MaxKeys=1)
    except Exception as exc:
        return "Signed list failed before upload. " + diagnostic(exc)
    if listing.get("Contents"):
        return "Probe prefix is occupied. No upload attempted."
    try:
        client.put_object(Bucket=bucket, Key=key, Body=body, IfNoneMatch="*")
    except Exception as exc:
        return f"Signed list passed. Write unconfirmed. {diagnostic(exc)} Probe key: {key}"

    error = None
    try:
        with closing(client.get_object(Bucket=bucket, Key=key)["Body"]) as stream:
            if stream.read(33) != body:
                error = "Read data did not match."
    except Exception as exc:
        error = "Read failed. " + diagnostic(exc)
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
        except Exception as exc:
            error = ((error + " ") if error else "") + f"Cleanup unconfirmed. {diagnostic(exc)} Inspect {key}."
    return error


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    failure = check()
    if failure:
        raise SystemExit(failure)
    print("R2 write, byte comparison, deletion and absence check passed.")
