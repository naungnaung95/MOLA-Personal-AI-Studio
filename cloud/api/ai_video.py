"""Operator-only fal pilot. Only the worker receives credentials."""
import base64
from io import BytesIO
import os
import time
from uuid import UUID

import httpx
from PIL import Image, ImageOps

from db import transaction
from providers import reserve

APP = "/fal-ai/wan-25-preview"
LIMIT = 48 * 1024 * 1024


def first_frame(photo, size):
    with Image.open(BytesIO(photo), formats=["JPEG"]) as source:
        frame = ImageOps.pad(source.convert("RGB"), size, color="black")
        out = BytesIO()
        frame.save(out, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def request_id(client, job, body):
    key = job["id"]
    with transaction() as db:
        if not db.one("SELECT id FROM users WHERE id=:o AND role='admin' AND suspended=0",
                      o=job["owner"]):
            raise PermissionError("Pilot access revoked")
        prior = db.one("SELECT external_id FROM provider_requests WHERE id=:i", i=key)
    if prior:
        if not prior["external_id"]:
            raise RuntimeError("Unconfirmed submission. Review invoice.")
        return str(UUID(prior["external_id"]))

    # Commit the unique hold BEFORE network I/O. Even a lost response must
    # never trigger a second billable POST for this job.
    reserve(key, 50)
    response = client.post(APP + "/image-to-video", json=body, headers={
        "X-Fal-No-Retry": "1", "X-Fal-Store-IO": "0",
        "X-Fal-Object-Lifecycle-Preference": '{"expiration_duration_seconds":3600}',
    })
    response.raise_for_status()
    external = str(UUID(response.json()["request_id"]))
    with transaction() as db:
        db.run("UPDATE provider_requests SET external_id=:e,status='submitted' "
               "WHERE id=:i AND status='uncertain'", i=key, e=external)
    return external


def download(url, destination):
    target = httpx.URL(url)
    host = target.host
    if (target.scheme != "https" or target.userinfo or target.port not in (None, 443)
            or not (host == "fal.media" or host.endswith(".fal.media"))):
        raise ValueError("Unexpected video host")
    # Never send queue credentials to the CDN or follow redirects.
    deadline = time.monotonic() + 90
    with httpx.stream("GET", target, timeout=25, trust_env=False,
                      headers={"Accept-Encoding": "identity"}) as response:
        response.raise_for_status()
        with destination.open("wb") as result:
            for chunk in response.iter_raw():
                if result.tell() + len(chunk) > LIMIT or time.monotonic() > deadline:
                    raise ValueError("Download limit")
                result.write(chunk)
    with destination.open("rb") as result:
        if result.read(8)[4:] != b"ftyp":
            raise ValueError("Expected MP4")


def generate(job, story, photo, size, destination, progress):
    secret = os.getenv("FAL_KEY", "").strip()
    if os.getenv("MOLA_AI_VIDEO") != "1" or not secret or story.get("ai_consent") is not True:
        raise PermissionError("AI video disabled")
    body = dict(prompt=story["prompt"].strip(), image_url=first_frame(photo, size),
                duration="5", resolution="720p", enable_prompt_expansion=False,
                enable_safety_checker=True)
    with httpx.Client(base_url="https://queue.fal.run", trust_env=False, timeout=30,
                      headers={"Authorization": "Key " + secret}) as client:
        external = request_id(client, job, body)
        route = f"{APP}/requests/{external}"
        progress(job, 10)
        deadline = time.monotonic() + 600
        running = False
        while time.monotonic() < deadline:
            state = client.get(route + "/status").raise_for_status().json()
            if state["status"] == "COMPLETED":
                if state.get("error"):
                    raise RuntimeError("Provider generation failed")
                result = client.get(route).raise_for_status().json()
                progress(job, 80)
                download(result["video"]["url"], destination)
                return
            if state["status"] not in ("IN_QUEUE", "IN_PROGRESS"):
                raise RuntimeError("Unknown generation state")
            if state["status"] == "IN_PROGRESS" and not running:
                progress(job, 35)
                running = True
            time.sleep(5)
        raise TimeoutError("Provider timeout")
