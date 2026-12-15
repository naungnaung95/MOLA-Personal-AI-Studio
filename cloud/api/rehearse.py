"""Offline isolation rehearsal. Run from cloud/api with python rehearse.py."""
import os
from concurrent.futures import ThreadPoolExecutor

if os.getenv("DATABASE_URL") or os.getenv("R2_BUCKET"):
    raise RuntimeError("Only temporary SQLite and local media are permitted")

from fastapi.testclient import TestClient
from main import app
from test_cloud import Suite, origin


def create(i):
    client = TestClient(app, base_url=origin, headers={"Origin": origin, "X-Mola": "1"},
                        client=(f"192.0.2.{i}", 45000))
    credentials = {"email": f"user{i}@example.org", "password": "demo-only-test-password"}
    for action in ("register", "login"):
        client.post("/api/"+action, json=credentials).raise_for_status()
    client.post("/api/projects", json={"name": str(i)}).raise_for_status()
    return client, i


def read(pair):
    client, i = pair
    projects = client.get("/api/studio").raise_for_status().json()["projects"]
    if [p["name"] for p in projects] != [str(i)]:
        raise AssertionError("Unexpected project visibility")


if __name__ == "__main__":
    suite = Suite()
    try:
        suite.setUp()
        clients = []
        with ThreadPoolExecutor(max_workers=10) as pool:
            for target in (10, 100):
                clients.extend(pool.map(create, range(len(clients)+1, target+1)))
                list(pool.map(read, clients))
                print(target, "customer projects isolated", flush=True)
    finally:
        suite.doCleanups()
