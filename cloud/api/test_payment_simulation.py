import unittest
import test_cloud
from db import transaction


class Simulation(unittest.TestCase):
    def test_admin_only_and_isolated(self):
        fixture = test_cloud.Suite()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        client = fixture.a
        path = "/api/admin/simulate-payment"
        payload = dict(method="kbzpay", credits=50, scenario="confirmed")
        self.assertEqual(client.post(path, json=payload).status_code, 403)
        with transaction() as db:
            db.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
            before = db.rows("SELECT * FROM wallets")
        for method, currency, amount in [('kbzpay', 'MMK', 25000), ('usdt', 'USDT', 5)]:
            for scenario, status, delta in [
                ('confirmed', 'confirmed', 50), ('duplicate', 'confirmed', 50),
                ('underpaid', 'review', 0), ('pending', 'pending', 0), ('failed', 'failed', 0)
            ]:
                r = client.post(path, json=dict(payload, method=method, scenario=scenario))
                self.assertEqual(r.json(), dict(simulation=True, currency=currency, due=amount,
                    deliveries=2 if scenario == 'duplicate' else 1, status=status,
                    simulated_credits=delta))
        for edit in [dict(credits=51), dict(method="live"), dict(amount=1)]:
            self.assertEqual(client.post(path, json=dict(payload, **edit)).status_code, 422)
        with transaction() as db:
            self.assertEqual(before, db.rows("SELECT * FROM wallets"))
            for table in ("wallet_transactions", "payments", "manual_transactions"):
                self.assertFalse(db.rows("SELECT * FROM " + table))
