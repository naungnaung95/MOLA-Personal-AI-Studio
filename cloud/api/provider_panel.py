"""Private worker telemetry. Only fixed filenames and sanitized values cross containers."""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from threading import Thread

import kie
import wavespeed
from db import now
from wan_errors import ProviderError

TARGETS = {
    "kie": "c1047552-986e-4d51-b9de-62639ae11424",
    "wave": "60dac3fd-a888-4b79-988c-074f87155a60",
    "customers": "83da9452-5968-44af-bd53-173168b907ce",
}
COST = {"kie": Decimal(40), "wave": Decimal("0.05")}


def latest(db, name):
    return db.one("""SELECT action,created,id FROM audit_logs WHERE target=:t
        AND action IN ('generation paused','generation resumed')
        ORDER BY created DESC,id DESC LIMIT 1""", t=TARGETS[name])


def allowed(db, name):
    row = latest(db, name)
    return not row or row["action"] == "generation resumed"


def path(name, suffix):
    return Path(os.environ["MOLA_PROVIDER_DIR"]) / (name + "." + suffix)


def age(file):
    try:
        return now() - int(file.stat().st_mtime)
    except FileNotFoundError:
        return 10**9


def online(name):
    return bool(os.getenv("MOLA_PROVIDER_DIR")) and age(path(name, "alive")) < 90


def probe(name):
    provider = kie if name == "kie" else wavespeed
    try:
        balance = Decimal(str(provider.balance()))
        if not balance.is_finite() or balance < 0:
            raise ValueError()
        return {"status": "Connected", "balance": float(balance),
                "clips": int(balance // COST[name]), "checked": now()}
    except ProviderError as error:
        status = {401: "Unauthorized", 403: "Access denied", 429: "Rate limited"}.get(
            error.code, "Provider error")
    except Exception:
        status = "Balance unavailable"
    return {"status": status, "checked": now()}


def publish(name):
    result = probe(name)
    temp = path(name, "tmp")
    temp.write_text(json.dumps(result, allow_nan=False))
    temp.replace(path(name, "json"))


def heartbeat(name, thread):
    # Never delay a generation or repeat its POST to check a balance.
    if not os.getenv("MOLA_PROVIDER_DIR"):
        return thread
    try:
        path(name, "alive").touch()
        check = path(name, "check")
        if (thread is None or not thread.is_alive()) and check.exists():
            check.unlink(missing_ok=True)
            thread = Thread(target=publish, args=(name,), daemon=True)
            thread.start()
    except OSError:
        pass
    return thread


def request_check(name):
    if online(name):
        file = path(name, "check")
        if age(file) >= 10 and age(path(name, "json")) >= 10:
            file.touch()
            return True
    return False


def snapshot(db):
    instant = datetime.now(timezone.utc)
    day = instant.replace(hour=0, minute=0, second=0, microsecond=0)
    usage = db.one("""SELECT COALESCE(SUM(CASE WHEN created>=:today THEN cents ELSE 0 END),0) AS today,
        COALESCE(SUM(cents),0) AS monthly FROM provider_usage WHERE created>=:month""",
        today=int(day.timestamp()), month=int(day.replace(day=1).timestamp()))
    outstanding = db.one("""SELECT COUNT(*) AS invoices, COALESCE(SUM(estimate),0) AS held
        FROM provider_requests WHERE status!='closed'""")
    cards = []
    for name, flag in (("kie", "KIE_ENABLED"), ("wave", "WAVESPEED_ENABLED"),
                       ("customers", "MOLA_CUSTOMER_WAN")):
        state = latest(db, name)
        card = {"id": name, "configured": os.getenv(flag) == "1",
                "paused": bool(state and state["action"] == "generation paused"),
                "version": state["id"] if state else None}
        if name != "customers":
            card["online"] = online(name)
            card["queued"] = db.one("SELECT COUNT(*) AS n FROM jobs WHERE status=:s",
                                    s=name+"_queued")["n"]
            if card["online"]:
                try:
                    report = json.loads(path(name, "json").read_text())
                    card.update({k: report[k] for k in ("status", "balance", "clips", "checked") if k in report})
                except (OSError, ValueError, TypeError):
                    pass
        cards.append(card)
    return {"cards": cards, **usage, **outstanding}
