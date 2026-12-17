import os
from pathlib import Path
from io import BytesIO

from PIL import Image, UnidentifiedImageError


def image_bytes(data, mime):
    try:
        with Image.open(BytesIO(data), formats=["JPEG","PNG"]) as im:
            if im.width*im.height > 8000000 or im.get_format_mimetype()!=mime:
                raise ValueError()
            out = BytesIO()
            im.convert("RGB").save(out,"JPEG",quality=92)
            return out.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        raise ValueError() from None


def remote():
    return os.getenv("R2_BUCKET")


def client():
    import boto3
    from botocore.config import Config
    config = Config(signature_version="s3v4", s3={"addressing_style": "path"},
                    request_checksum_calculation="when_required",
                    response_checksum_validation="when_required")
    return boto3.client("s3", region_name="auto", config=config,
                        endpoint_url=os.environ["R2_ENDPOINT"].rstrip("/"))


def path(key):
    return Path(os.environ["MEDIA"])/key


def put(key,data):
    if remote():
        client().put_object(Bucket=remote(),Key=key,Body=data)
    else:
        path(key).write_bytes(data)


def delete(key):
    if remote():
        client().delete_object(Bucket=remote(),Key=key)
    else:
        path(key).unlink(missing_ok=True)


def read(key):
    if remote():
        return client().get_object(Bucket=remote(),Key=key)["Body"].read()
    return path(key).read_bytes()


def signed(key, ttl=90, inline=False, content_type=None):
    params = {"Bucket":remote(), "Key":key,
              "ResponseContentDisposition":"inline" if inline else "attachment"}
    if inline and content_type:
        params["ResponseContentType"] = content_type
    return client().generate_presigned_url("get_object",Params=params,ExpiresIn=ttl)


def wav_bytes(data):
    """Strip ancillary chunks and reject malformed or compressed audio."""
    import wave
    import struct

    try:
        with wave.open(BytesIO(data), "rb") as source:
            channels = source.getnchannels()
            rate = source.getframerate()
            frames = source.getnframes()
            if (channels not in (1, 2) or source.getsampwidth() != 2
                    or not 8000 <= rate <= 48000 or not 0 < frames <= 180 * rate
                    or source.getcomptype() != "NONE"):
                raise ValueError()
            samples = source.readframes(frames)
            if len(samples) != frames * channels * 2:
                raise ValueError()
        result = BytesIO()
        with wave.open(result, "wb") as target:
            target.setparams((channels, 2, rate, frames, "NONE", "uncompressed"))
            target.writeframes(samples)
        return result.getvalue()
    except (wave.Error, EOFError, struct.error, OSError, RuntimeError):
        raise ValueError() from None
