import hashlib
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from access.gate import Gate
from launch import settings, database_url, preflight

HOST = "ep-test-001.ap-southeast-1.aws.neon.tech"
ENV = dict(STAGING_HOST="staging.example.org", R2_BUCKET="mola-media",
           R2_ENDPOINT="https://" + "b"*32 + ".r2.cloudflarestorage.com",
           AWS_ACCESS_KEY_ID="a"*32, AWS_SECRET_ACCESS_KEY="c"*64,
           NEON_DATABASE_URL=f"postgresql://tester:fake%40pw@{HOST}/neondb")


class TestStage(unittest.TestCase):
    def setUp(self):
        pin = patch("neon_check.STAGING_HOST_SHA256", hashlib.sha256(HOST.encode()).hexdigest())
        pin.start()
        self.addCleanup(pin.stop)

    def test_guard(self):
        origin, db = settings(ENV)
        self.assertEqual(origin, "https://staging.example.org")
        self.assertEqual(db["password"], "fake@pw")
        for field, bad in (("STAGING_HOST", "production.example.org"), ("R2_BUCKET", "production"),
                           ("R2_ENDPOINT", ENV["R2_ENDPOINT"] + ".example.org"),
                           ("AWS_SECRET_ACCESS_KEY", ""), ("AWS_ACCESS_KEY_ID", ""),
                           ("NEON_DATABASE_URL", ENV["NEON_DATABASE_URL"].replace("001", "002"))):
            with self.assertRaises(ValueError):
                settings({**ENV, field: bad})

    def test_preflight(self):
        pg, media = MagicMock(), MagicMock()
        conn = pg.connect.return_value.__enter__.return_value
        with patch.dict(sys.modules, psycopg=pg, storage=media):
            conn.execute.return_value.fetchall.return_value = [("002",)]
            with self.assertRaises(SystemExit):
                preflight({})
            media.client.assert_not_called()
            conn.execute.return_value.fetchall.return_value = [("003",)]
            preflight({})
            self.assertEqual(conn.execute.call_args_list[0].args[0], "SET TRANSACTION READ ONLY")
            self.assertEqual([c[0] for c in media.client.return_value.method_calls], ["list_objects_v2"])

    @unittest.skipUnless(os.getenv("TEST_SQLALCHEMY"), "CI driver round trip")
    def test_database_url(self):
        from sqlalchemy.engine import make_url
        from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg
        _, settings_db = settings(ENV)
        url = make_url(database_url(settings_db))
        _, params = PGDialect_psycopg().create_connect_args(url)
        self.assertEqual(params["password"], "fake@pw")
        self.assertEqual(params["host"], HOST)
        self.assertEqual(params["sslmode"], "verify-full")
        self.assertEqual(params["channel_binding"], "require")
        self.assertEqual(params["dbname"], "neondb")

    def test_access(self):
        gate = Gate("example.cloudflareaccess.com", "a"*64)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        gate.keys = MagicMock()
        gate.keys.get_signing_key_from_jwt.return_value.key = key.public_key()
        claims = dict(iss=gate.issuer, aud=[gate.audience], sub="tester", type="app",
                      email="tester@example.org", exp=int(time.time()) + 300, iat=int(time.time()))
        def sign(data):
            return jwt.encode(data, key, algorithm="RS256", headers={"kid": "one"})
        self.assertTrue(gate.allowed(sign(claims)))
        for change in (dict(exp=1), dict(iss="https://other"), dict(aud=["b"*64]),
                       dict(type="org"), dict(email="")):
            self.assertFalse(gate.allowed(sign({**claims, **change})))
        for invalid in (None, "", "bad", sign(claims) + "zz"):
            self.assertFalse(gate.allowed(invalid))
        gate.keys.get_signing_key_from_jwt.side_effect = RuntimeError()
        self.assertFalse(gate.allowed(sign(claims)))
        with self.assertRaises(ValueError):
            Gate("example.cloudflareaccess.com.invalid", "a"*64)
