"""Job-specific wallet checks and a read-only reconciliation report."""
from db import now


def open_hold(db, owner, key, amount):
    """Caller locks the wallet before finalizing any reservation."""
    if type(amount) is not int or amount <= 0:
        return False
    return bool(db.one("""SELECT id FROM wallet_transactions
        WHERE owner=:o AND event=:r AND held=:h AND delta=0
        AND NOT EXISTS (SELECT 1 FROM wallet_transactions WHERE event IN (:c,:l))""",
        o=owner, r="reserve:"+key, h=amount, c="capture:"+key, l="release:"+key))


def report(db):
    # One statement gives a consistent snapshot even while a worker commits.
    checked = now()
    rows = db.rows("""
        WITH totals AS (
          SELECT owner,SUM(delta) AS credits,SUM(held) AS locked
          FROM wallet_transactions GROUP BY owner
        ), issues AS (
          SELECT 'wallet' AS kind, CAST(u.id AS TEXT) AS reference, u.email AS account,
                 w.balance AS actual,COALESCE(t.credits,0) AS expected,
                 w.reserved AS held,COALESCE(t.locked,0) AS expected_held
          FROM users u LEFT JOIN wallets w ON w.owner=u.id LEFT JOIN totals t ON t.owner=u.id
          WHERE w.owner IS NULL OR w.balance<>COALESCE(t.credits,0)
             OR w.reserved<>COALESCE(t.locked,0)
          UNION ALL
          SELECT CASE WHEN j.id IS NULL OR j.status IN ('failed','complete')
                          OR t.delta<>0 OR t.held<=0 THEN 'orphan' ELSE 'delayed' END,
                 substr(t.event,9), u.email, NULL,NULL,t.held,NULL
          FROM wallet_transactions t JOIN users u ON u.id=t.owner
          LEFT JOIN jobs j ON 'reserve:' || CAST(j.id AS TEXT)=t.event AND j.owner=t.owner
          WHERE t.event LIKE 'reserve:%' AND (j.id IS NULL OR j.status IN ('failed','complete')
                 OR t.created<=:cutoff OR t.delta<>0 OR t.held<=0)
            AND NOT EXISTS (SELECT 1 FROM wallet_transactions x WHERE x.owner=t.owner
                  AND x.event IN ('capture:' || substr(t.event,9),'release:' || substr(t.event,9)))
          UNION ALL
          SELECT 'settlement',substr(x.event,9),u.email,x.delta,
                 CASE WHEN x.event LIKE 'capture:%' THEN -r.held ELSE 0 END,x.held,-r.held
          FROM wallet_transactions x JOIN users u ON u.id=x.owner
          LEFT JOIN wallet_transactions r ON r.event='reserve:' || substr(x.event,9) AND r.owner=x.owner
          WHERE (x.event LIKE 'capture:%' OR x.event LIKE 'release:%')
            AND (r.id IS NULL OR r.held<=0 OR r.delta<>0 OR x.held<>-r.held
                 OR x.delta<>CASE WHEN x.event LIKE 'capture:%' THEN -r.held ELSE 0 END
                 OR EXISTS (SELECT 1 FROM wallet_transactions y
                     WHERE y.event='release:' || substr(x.event,9) AND x.event LIKE 'capture:%'))
          UNION ALL
          SELECT 'blocked', CAST(j.id AS TEXT),u.email,NULL,NULL,NULL,NULL
          FROM jobs j JOIN users u ON u.id=j.owner
          WHERE j.status='failed' AND EXISTS (SELECT 1 FROM job_events e WHERE e.job=j.id
             AND e.status='wan_error:billing')
          UNION ALL
          SELECT 'provider',b.month,'USD cents',b.spent,COALESCE(SUM(u.cents),0),b.reserved,
                 SUM(CASE WHEN r.status IN ('submitted','uncertain') THEN r.estimate ELSE 0 END)
          FROM provider_budgets b LEFT JOIN provider_requests r ON r.month=b.month
          LEFT JOIN provider_usage u ON u.request_id=r.id
          GROUP BY b.month,b.spent,b.reserved
          HAVING b.spent<>COALESCE(SUM(u.cents),0)
             OR b.reserved<>SUM(CASE WHEN r.status IN ('submitted','uncertain') THEN r.estimate ELSE 0 END)
             OR SUM(CASE WHEN (r.status='closed' AND u.id IS NULL)
                       OR (r.status<>'closed' AND u.id IS NOT NULL) THEN 1 ELSE 0 END)>0
        )
        SELECT *, COUNT(*) OVER() AS issue_count FROM issues
        ORDER BY CASE WHEN kind='delayed' THEN 1 ELSE 0 END, kind, reference LIMIT 50
        """, cutoff=checked-3600)
    return {"checked": checked, "count": rows[0]["issue_count"] if rows else 0, "rows": rows}
