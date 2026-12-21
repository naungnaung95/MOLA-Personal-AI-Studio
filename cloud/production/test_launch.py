import hashlib
import unittest
from unittest.mock import patch, Mock

import launch


class Production(unittest.TestCase):
    def test_settings(self):
        host = "ep-test.example.neon.tech"
        env = dict(PROD_HOST="studio.example.org",R2_BUCKET="mola-prod-example",
                   R2_ENDPOINT="https://"+"a"*32+".r2.cloudflarestorage.com",
                   PROD_DATABASE_URL=f"postgresql://fake:p%40ss@{host}/neondb?sslmode=require")
        with self.assertRaises(ValueError):
            launch.settings(env)
        with patch.object(launch,"ENDPOINT",hashlib.sha256(host.encode()).hexdigest()):
            origin, params = launch.settings(env)
            self.assertEqual(origin,"https://studio.example.org")
            self.assertEqual(params["sslmode"],"verify-full")
            self.assertEqual(params["password"],"p@ss")
            for bad in [dict(PROD_HOST="staging.example.org"),dict(R2_BUCKET="mola-media"),
                        dict(PROD_HOST="preview.app.github.dev"),dict(R2_ENDPOINT="http://example.org")]:
                with self.assertRaises(ValueError):
                    launch.settings({**env,**bad})

    def test_schema(self):
        conn = Mock()
        conn.execute.return_value.fetchone.side_effect = [(None,),None]
        self.assertEqual(launch.inspect(conn),"empty")
        conn.execute.return_value.fetchone.side_effect = [(None,),(1,)]
        with self.assertRaises(SystemExit):
            launch.inspect(conn)
        for version in ["003","004"]:
            conn.execute.return_value.fetchone.side_effect = [("alembic_version",)]
            conn.execute.return_value.fetchall.return_value = [(version,)]
            if version == "003":
                with self.assertRaises(SystemExit):
                    launch.inspect(conn)
            else:
                self.assertEqual(launch.inspect(conn),"ready")
