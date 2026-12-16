import hashlib
import os
import unittest
from unittest.mock import patch, MagicMock

from neon_check import parameters, verify, main

SAMPLE = "postgresql://tester:test%40only@ep-demo-001.ap-southeast-1.aws.neon.tech/neondb"


class TestNeon(unittest.TestCase):
    def setUp(self):
        digest = hashlib.sha256(b"ep-demo-001.ap-southeast-1.aws.neon.tech").hexdigest()
        pin = patch("neon_check.STAGING_HOST_SHA256", digest)
        pin.start()
        self.addCleanup(pin.stop)

    def test_pooled_copy_uses_only_pinned_direct_host(self):
        value = SAMPLE.replace("001.", "001-pooler.").replace("test%40only", "pw-pooler")
        settings = parameters(value + "?sslmode=require&channel_binding=require")
        self.assertEqual(settings["host"], "ep-demo-001.ap-southeast-1.aws.neon.tech")
        self.assertEqual(settings["password"], "pw-pooler")
        self.assertEqual(settings["sslmode"], "verify-full")
        self.assertEqual(settings["channel_binding"], "require")

    def test_wrong_branch_or_database_never_connects(self):
        driver = MagicMock()
        for value in (SAMPLE.replace("001.", "002."), SAMPLE.replace("001.", "002-pooler."),
                      SAMPLE.replace("001.", "001-pooler-pooler."), SAMPLE.replace("neondb", "other"),
                      SAMPLE.replace("ap-southeast-1", "us-east-1")):
            with patch.dict(os.environ, NEON_DATABASE_URL=value), patch.dict("sys.modules", psycopg=driver), \
                    patch("neon_check.logging.disable"):
                self.assertTrue(main())
                driver.connect.assert_not_called()

    def test_secure_defaults(self):
        settings = parameters(SAMPLE + "?sslmode=require&channel_binding=require")
        self.assertEqual(settings["sslmode"], "verify-full")
        self.assertEqual(settings["channel_binding"], "require")
        self.assertEqual(settings["password"], "test@only")

    def test_reject_other_hosts_and_overrides(self):
        for bad in (None, "", SAMPLE.replace("001.", "002-pooler."),
                    SAMPLE.replace(".tech/", ".tech.example.org/"), SAMPLE+"?host=localhost",
                    SAMPLE+"?options=unsafe", SAMPLE+"?sslmode=disable", SAMPLE+"#fragment",
                    SAMPLE.replace("/neondb", ":5555/neondb"), SAMPLE+"?sslmode=require&sslmode=require"):
            with self.assertRaises(ValueError):
                parameters(bad)

    def test_copy_formats(self):
        for value in [f" {SAMPLE}\n", f"psql '{SAMPLE}'", f'"{SAMPLE}"']:
            self.assertEqual(parameters(value), parameters(SAMPLE))
        for bad in [f"psql '{SAMPLE}' --command test", f"'{SAMPLE}' extra", f"URL={SAMPLE}"]:
            with self.assertRaises(ValueError):
                parameters(bad)

    def test_private_diagnostics(self):
        for value, expected in [
            ("", "Missing"),
            (SAMPLE.replace("001.", "002-pooler."), "Unexpected"),
            (SAMPLE + "?private-error", "Malformed"),
            (SAMPLE + "?options=private-error", "unsupported"),
            (SAMPLE.replace(".tech/", ".tech:private-error/"), "Check NEON"),
            (SAMPLE.replace("test%40only", ""), "password"),
        ]:
            with patch.dict(os.environ, NEON_DATABASE_URL=value), patch("neon_check.logging.disable"):
                message = main()
                self.assertIn(expected, message)
                for secret in ("private-error", "tester", "test%40only", "ep-demo"):
                    self.assertNotIn(secret, message)

    def test_read_only_first(self):
        conn = MagicMock()
        conn.execute.return_value.fetchone.return_value = (1, "on", False)
        self.assertFalse(verify(conn))
        self.assertEqual(conn.execute.call_args_list[0].args[0], "SET TRANSACTION READ ONLY")
        conn.execute.return_value.fetchone.return_value = (1, "off", False)
        with self.assertRaises(RuntimeError):
            verify(conn)

    def test_redacted_error(self):
        driver = MagicMock()
        driver.connect.side_effect = RuntimeError("private-error")
        with patch.dict(os.environ, NEON_DATABASE_URL=SAMPLE), patch.dict("sys.modules", psycopg=driver), \
                patch("neon_check.logging.disable"):
            self.assertNotIn("private-error", main())

    @unittest.skipUnless(os.getenv("MOLA_DISPOSABLE_TEST") == "yes", "CI disposable PostgreSQL only")
    def test_disposable_postgres(self):
        import psycopg
        url = os.environ["DATABASE_URL"]
        self.assertEqual(url, "postgresql+psycopg://postgres@127.0.0.1/mola_test")
        with psycopg.connect(url.replace("+psycopg", "")) as conn:
            self.assertTrue(verify(conn))
