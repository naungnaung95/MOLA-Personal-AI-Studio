"""Hourly housekeeping. Financial discrepancies are reported, never auto-corrected."""
import json
import logging
import time

from db import now, transaction


def sweep():
    with transaction() as db:
        expired = db.run("DELETE FROM sessions WHERE expires <= :n", n=now()).rowcount
        wallets = db.rows("""
            SELECT w.owner FROM wallets w
            LEFT JOIN wallet_transactions t ON t.owner=w.owner
            GROUP BY w.owner,w.balance,w.reserved
            HAVING w.balance<>COALESCE(SUM(t.delta),0)
                OR w.reserved<>COALESCE(SUM(t.held),0)
        """)
        budgets = db.rows("""
            SELECT b.month FROM provider_budgets b
            LEFT JOIN provider_requests r ON b.month=r.month
            LEFT JOIN provider_usage u ON r.id=u.request_id
            GROUP BY b.month,b.spent,b.reserved
            HAVING b.spent<>COALESCE(SUM(u.cents),0)
                OR b.reserved<>SUM(CASE WHEN r.status IN ('submitted','uncertain')
                                        THEN r.estimate ELSE 0 END)
                OR COUNT(u.id)<>SUM(CASE WHEN r.status='closed' THEN 1 ELSE 0 END)
        """)
        pending = db.one("SELECT COUNT(*) AS n FROM provider_requests WHERE status!='closed'")
        return {"expired_sessions": expired, "wallet_mismatches": len(wallets),
                "budget_mismatches": len(budgets), "pending_invoices": pending["n"]}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from kie_worker import sweep_stale
    next_audit = 0
    while True:
        try:
            sweep_stale()
            if time.monotonic() >= next_audit:
                counts = sweep()
                next_audit = time.monotonic() + 3600
                alert = counts["wallet_mismatches"] or counts["budget_mismatches"]
                logging.log(logging.ERROR if alert else logging.INFO, json.dumps(counts))
        except Exception as error:
            logging.error(json.dumps({"maintenance_error": type(error).__name__}))
        time.sleep(60)
