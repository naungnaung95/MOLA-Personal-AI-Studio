"""WaveSpeed Wan 2.2 5B image-to-video. No automatic submission retries."""
import ipaddress
import math
import os
import re
import socket
from typing import Literal
from uuid import UUID

import httpx
from wan_errors import check_response
from pydantic import BaseModel, ConfigDict, Field

from kie import probe_mp4

BASE = "https://api.wavespeed.ai/api/v3"
ENDPOINT = "/wavespeed-ai/wan-2.2/i2v-5b-720p"
CENTS = 5


class WaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    model: Literal["wan22"]
    key: UUID
    project: UUID
    image: UUID
    prompt: str = Field(min_length=2, max_length=1500)

    def task(self, url):
        if not url or not url.startswith("https://"):
            raise ValueError("Expected signed source URL")
        return {"image": url, "prompt": self.prompt}


def request(path, task=None):
    key = os.environ["WAVESPEED_API_KEY"].strip()
    if not key or any(c.isspace() for c in key):
        raise ValueError("Missing WaveSpeed key")
    with httpx.Client(timeout=60, trust_env=False, follow_redirects=False) as client:
        result = client.request("GET" if task is None else "POST", BASE + path,
                                headers={"Authorization": "Bearer " + key}, json=task)
        body = check_response(result, kie=False)
    return body.get("data", body)


def balance():
    value = float(request("/balance")["balance"])
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid WaveSpeed balance")
    return value


def task_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}", value):
        raise ValueError("Invalid WaveSpeed prediction ID")
    return value


def submit(task):
    return task_id(request(ENDPOINT, task)["id"])


def poll(identifier):
    result = request("/predictions/" + task_id(identifier) + "/result")
    if result.get("id", identifier) != identifier:
        raise ValueError("Prediction mismatch")
    if result["status"] in ("failed", "cancelled", "timeout", "deleted"):
        return False
    if result["status"] != "completed":
        return None
    return download(result["outputs"][0])


def download(raw):
    # CDN hosts may vary. Pin a public IPv4 address, preserving TLS verification
    # for the original hostname. Never forward the API token to output hosts.
    url = httpx.URL(raw)
    host = url.raw_host.decode("ascii")
    if url.scheme != "https" or url.port or url.userinfo or not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        raise ValueError("Invalid output URL")
    ip = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    addr = ipaddress.ip_address(ip)
    if not addr.is_global or addr.is_multicast or addr.is_reserved:
        raise ValueError("Nonpublic output host")
    data = bytearray()
    with httpx.Client(timeout=60, trust_env=False) as client, client.stream(
                      "GET", url.copy_with(host=ip),
                      follow_redirects=False, extensions={"sni_hostname": host},
                      headers={"Host": host, "Accept-Encoding": "identity"}) as response:
        response.raise_for_status()
        for chunk in response.iter_raw():
            if len(data) + len(chunk) > 100_000_000:
                raise ValueError("Video too large")
            data.extend(chunk)
    return bytes(data)


def validate(data):
    meta = probe_mp4(data)
    video = next(s for s in meta["streams"] if s["codec_type"] == "video")
    short, long = sorted((video["width"], video["height"]))
    # Wan can align the short side to a 32-pixel boundary (704 for 720p).
    if not (704 <= short <= 1280 and long <= 2048 and 0 < float(meta["format"]["duration"]) <= 60):
        raise ValueError("Unexpected Wan 2.2 video")
