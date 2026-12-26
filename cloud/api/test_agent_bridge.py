import os
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from db import transaction, schema, uid, now, url
from main import app, attempts, digest


@unittest.skipIf(url, "requires disposable SQLite")
class AgentBridge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.owner, self.agent, self.token = uid(), uid(), secrets.token_urlsafe(32)
        key = secrets.token_urlsafe(32)
        origin = "https://localhost"
        env = patch.dict(os.environ, MOLA_TEST_DB=tmp.name+"/test.db", ORIGIN=origin,
                         MOLA_BRIDGE_SECRET=key, MOLA_TRIAL_OWNERS=self.owner)
        env.start()
        self.addCleanup(env.stop)
        attempts.clear()
        with transaction() as db:
            db.conn.executescript(schema())
            db.conn.executescript(Path(__file__).with_name("agent_links.sql").read_text())
            db.run("INSERT INTO users(id,email,password,created) VALUES(:o,'test@example.org','-',0)",o=self.owner)
            db.run("INSERT INTO wallets(owner) VALUES(:o)",o=self.owner)
            db.run("INSERT INTO sessions VALUES(:s,:o,:t,:x)",s=uid(),o=self.owner,
                   t=digest(self.token),x=now()+600)
        self.web = TestClient(app,base_url=origin,headers={"Origin":origin,"X-Mola":"1"})
        self.web.cookies.set("__Host-mola",self.token)
        self.auth = {"Authorization":"Bearer "+key}

    def call(self, action, agent=None):
        return self.web.post("/internal/agent",headers=self.auth,
                             json={"agent":agent or self.agent,"action":action})

    def pair(self, agent=None):
        code = self.call("pair",agent).json()["code"]
        approve = lambda: self.web.post("/api/agent/approve",json={"code":code})
        self.assertEqual(approve().status_code,200)
        self.assertEqual(approve().status_code,403)

    def test_ownership_and_logout(self):
        self.assertEqual(self.web.post("/internal/agent",json={}).status_code,401)
        self.assertEqual(self.call("account").status_code,403)
        self.pair()
        self.assertEqual(self.call("account").json()["available"],0)
        self.assertEqual(self.call("account",uid()).status_code,403)
        self.assertFalse(self.call("services").json()["generation_enabled"])
        self.web.post("/api/logout")
        self.assertEqual(self.call("account").status_code,403)

    def test_one_central_grant(self):
        other = uid()
        self.pair()
        self.pair(other)
        with ThreadPoolExecutor(4) as pool:
            grants = list(pool.map(lambda a:self.call("claim",a).json(), [self.agent,other]*4))
        self.assertEqual(sum(g["newly_granted"] for g in grants),2)
        self.assertEqual(self.call("account",other).json()["balance"],2)
        self.assertEqual(sorted(len(self.call("history",a).json()["transactions"])
                                for a in (self.agent,other)), [0,1])

    def test_no_grant_for_unverified_owner(self):
        self.pair()
        with patch.dict(os.environ, MOLA_TRIAL_OWNERS=""):
            self.assertEqual(self.call("claim").json()["newly_granted"],0)

    def test_services(self):
        self.pair()
        with patch.dict(os.environ, R2_BUCKET="example", KIE_ENABLED="1",
                        MOLA_CUSTOMER_WAN="1", WAVESPEED_ENABLED="1", WAVESPEED_CONFIGURED="1"), \
                patch("storage.client") as client, patch("provider_panel.online", return_value=True):
            result = self.call("services").json()
            self.assertTrue(all(result[k] for k in ("r2_readable", "kie_enabled", "wavespeed_enabled")))
            client.return_value.list_objects_v2.assert_called_once()
            client.return_value.list_objects_v2.side_effect = RuntimeError("private")
            self.assertFalse(self.call("services").json()["r2_readable"])

    def test_expired_code(self):
        code = self.call("pair").json()["code"]
        with transaction() as db:
            db.run("UPDATE mola_agent_links SET expires=0")
        self.assertEqual(self.web.post("/api/agent/approve",json={"code":code}).status_code,403)
