"""Exercise real job transitions against SQLite with all external services mocked."""
from uuid import uuid4
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException

import kie
import kie_worker as worker
import main
import maintenance
import providers
import storage
import wan_errors
import wavespeed
from db import now, schema, transaction, uid, url


@unittest.skipIf(url, "SQLite-only tests")
class Recovery(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, MOLA_TEST_DB=folder+"/test.db",
            KIE_ENABLED="1", MOLA_ADMIN_FREE="0", WAVESPEED_ENABLED="1",
            WAVESPEED_CONFIGURED="1", R2_BUCKET="mock", KIE_API_KEY="test"))
        with sqlite3.connect(os.environ["MOLA_TEST_DB"]) as db:
            db.executescript(schema())
            db.execute("CREATE TABLE manual_transactions(id,owner,reference,amount_mmk,delta,created)")
        self.owner, self.project, self.image = uid(),uid(),uid()
        self.user = {"id":self.owner, "role":"admin"}
        with transaction() as db:
            db.run("INSERT INTO users(id,email,password,role,created) VALUES(:i,'x','x','admin',0)",i=self.owner)
            db.run("INSERT INTO wallets(owner) VALUES(:o)",o=self.owner)
            main.credit(db,self.owner,"seed",20,0)
            db.run("INSERT INTO projects VALUES(:i,:o,'project',0)",i=self.project,o=self.owner)
            db.run("INSERT INTO assets VALUES(:i,:o,'image',123,:n)",i=self.image,o=self.owner,n=now())
        self.spec = kie.WanRequest(project=self.project,image=self.image,key=uid(),prompt="Slow waves")
        self.enterContext(patch.object(storage,"read",return_value=b"image"))
        self.enterContext(patch.object(storage,"signed",return_value="https://private.invalid/image"))
        self.enterContext(patch.object(storage,"put"))
        self.enterContext(patch.object(kie,"balance",return_value=80))
        self.submit = self.enterContext(patch.object(kie,"submit",return_value="abc"))
        self.enterContext(patch.object(wavespeed,"balance",return_value=5))
        self.wave = self.enterContext(patch.object(wavespeed,"submit",return_value="xyz"))
        self.enterContext(patch.object(kie,"poll",return_value=b"movie"))
        self.enterContext(patch.object(kie,"validate"))

    def post(self, spec=None):
        with transaction() as db:
            return main.generate_wan(spec or self.spec, self.user, db)["id"]

    def state(self, status, invoice, balance=20, reserved=0):
        with transaction() as db:
            self.assertEqual(db.one("SELECT status FROM jobs")["status"],status)
            self.assertEqual(db.one("SELECT status FROM provider_requests")["status"],invoice)
            self.assertEqual(db.one("SELECT balance,reserved FROM wallets"),
                             dict(balance=balance,reserved=reserved))
        audit = maintenance.sweep()
        self.assertEqual((audit["wallet_mismatches"],audit["budget_mismatches"]),(0,0))

    def test_rejection_safe_and_idempotent(self):
        key = self.post()
        response = httpx.Response(422, json={"msg":"Bearer SECRET https://private.invalid/token"})
        self.submit.side_effect = lambda task: wan_errors.check_response(response,kie=True)
        with self.assertLogs(level="WARNING") as logs:
            worker.tick()
        self.state("failed","closed")
        self.assertEqual(self.post(),key)
        self.assertFalse(worker.tick())
        self.submit.assert_called_once()
        with transaction() as db:
            job = main.studio(self.user,db)["jobs"][0]
        self.assertIn("422",job["failure"])
        self.assertFalse(job["review"])
        self.assertNotIn("SECRET",str(logs.output)+str(job))

    def test_unknown_reconcile_then_allow_new_key(self):
        key = self.post()
        self.submit.side_effect = TimeoutError("sensitive")
        worker.tick()
        self.state("failed","uncertain")
        new = self.spec.model_copy(update={"key":uuid4()})
        with self.assertRaises(HTTPException):
            self.post(new)
        with transaction() as db:
            main.reconcile_invoice(key,main.Invoice(cents=20, confirmed=True),self.user,db)
        self.state("failed","closed")
        self.assertNotEqual(self.post(new),key)
        self.submit.assert_called_once()

    def stale(self, wave=False, external=None, delay=-1):
        spec = wavespeed.WaveRequest(project=self.project,image=self.image,key=uid(),
                                     model="wan22",prompt="Slow waves") if wave else self.spec
        key = self.post(spec)
        with transaction() as db:
            providers.reserve_in(db,key,5 if wave else 20)
            worker.transition(db,key,"wave_sending" if wave else "kie_sending",10,delay)
            if external:
                db.run("UPDATE provider_requests SET external_id=:e,status='submitted'",e=external)
        return key

    def test_existing_stuck_job_and_waiver(self):
        os.environ["MOLA_ADMIN_FREE"]="1"
        self.stale()
        os.environ["KIE_ENABLED"]="0"
        self.assertEqual(worker.sweep_stale(),1)
        self.assertEqual(worker.sweep_stale(),0)
        self.state("failed","uncertain")
        self.submit.assert_not_called()

    def test_preview_recovers_without_live_workers(self):
        import worker as renderer
        os.environ.update(KIE_ENABLED="0", WAVESPEED_ENABLED="0")
        with patch.dict(os.environ, KIE_ENABLED="1"):
            self.stale()
        with patch.object(renderer.time, "sleep", side_effect=StopIteration) as sleep:
            with self.assertRaises(StopIteration):
                renderer.preview_recovery()
        sleep.assert_called_once_with(60)
        self.state("failed", "uncertain")
        self.submit.assert_not_called()
        self.wave.assert_not_called()
        kie.poll.assert_not_called()
        with transaction() as db:
            job = main.studio(self.user, db)["jobs"][0]
        self.assertTrue(job["review"])
        self.assertEqual(job["progress"], 0)

    def test_known_id_resumes_poll_only(self):
        self.stale(external="abc")
        worker.tick()
        self.state("kie_waiting","submitted",reserved=4)
        worker.tick()
        self.state("complete","submitted",balance=16)
        self.submit.assert_not_called()
        kie.poll.assert_called_once_with("abc")

    def test_wave_isolation(self):
        self.stale(wave=True)
        self.assertFalse(worker.tick())
        worker.tick(wave=True)
        self.state("failed","uncertain")
        self.wave.assert_not_called()

    def test_live_lease_cannot_be_cleared(self):
        key = self.stale(delay=180)
        self.assertEqual(worker.sweep_stale(),0)
        self.assertFalse(worker.tick())
        with self.assertRaises(HTTPException), transaction() as db:
            main.reconcile_invoice(key,main.Invoice(cents=0,confirmed=True),self.user,db)
        self.state("kie_sending","uncertain",reserved=4)

    def test_response_with_possible_task_keeps_hold(self):
        self.post()
        response = httpx.Response(200,request=httpx.Request("POST","https://test.invalid"),
                                  json={"code":422,"data":{"taskId":"maybe"}})
        self.submit.side_effect = lambda task: wan_errors.check_response(response,kie=True)
        worker.tick()
        self.state("failed","uncertain")

    def test_provider_code_without_http_error(self):
        response = httpx.Response(200,request=httpx.Request("POST","https://test.invalid"),
                                 json={"code":402,"msg":"sensitive"})
        with patch.object(httpx.Client,"request",return_value=response):
            with self.assertRaises(wan_errors.ProviderError) as caught:
                kie.request("/jobs/createTask",json={})
        self.assertTrue(caught.exception.rejected)
        self.assertEqual(caught.exception.code,402)
        self.assertNotIn("sensitive",str(caught.exception))


if __name__ == "__main__":
    unittest.main()
