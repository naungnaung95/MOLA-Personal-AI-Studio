"""Expire visual media, retaining metadata required by foreign keys."""
import logging
import time
from uuid import UUID

import storage
from db import now, transaction

LIFETIME = 30 * 86400
DUE = "kind IN ('image','video','kbzpay','wavepay') AND created <= :cutoff"


def remaining(item):
    if item["kind"] in ("image", "video", "kbzpay", "wavepay"):
        return max(0, item["created"] + LIFETIME - now()) if item["size"] else 0
    return None


def purge():
    cutoff = now() - LIFETIME
    with transaction() as db:
        candidates = db.rows(f"SELECT id FROM assets WHERE size>0 AND {DUE}", cutoff=cutoff)
    removed = 0
    for item in candidates:
        try:
            key = str(UUID(item["id"]))
            with transaction() as db:
                if not db.one(f"SELECT id FROM assets WHERE id=:key AND size>0 AND {DUE}" + db.lock,
                              key=key, cutoff=cutoff):
                    continue
                if storage.remote():
                    storage.client().delete_object(Bucket=storage.remote(), Key=key)
                else:
                    storage.path(key).unlink(missing_ok=True)
                db.run("UPDATE assets SET size=0 WHERE id=:key", key=key)
            removed += 1
        except Exception as exc:
            logging.error("Media removal failed, retry next sweep (%s)", type(exc).__name__)
    return removed


if __name__ == "__main__":
    while True:
        purge()
        time.sleep(3600)
