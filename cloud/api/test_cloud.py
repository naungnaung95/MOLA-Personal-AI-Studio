import os
import tempfile
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from db import schema, transaction, url
from main import app, attempts

origin = "https://localhost"


class Suite(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        os.environ.update(MOLA_TEST_DB=self.temp.name+"/test.db",ORIGIN=origin,MEDIA=self.temp.name)
        attempts.clear()
        with transaction() as d:
            if url:
                if not url.endswith("/mola_test") or os.getenv("MOLA_DISPOSABLE_TEST") != "yes":
                    raise RuntimeError("Test requires a disposable mola_test DB")
                d.run("TRUNCATE users,provider_budgets CASCADE")
            else:
                d.conn.executescript(schema())
                d.conn.executescript(Path(__file__).with_name("manual.sql").read_text())
                d.run("ALTER TABLE users ADD COLUMN recovery_hash TEXT")
        self.a = self.account("a")

    def account(self,name):
        c = TestClient(app, base_url=origin,headers={"Origin":origin,"X-Mola":"1"})
        data = dict(email=name+"@example.org",password="local-test-phrase")
        assert c.post("/api/register",json=data).is_success
        assert c.post("/api/login",json=data).is_success
        return c

    def test_codespaces_registration(self):
        from unittest.mock import patch
        host = "sample-preview-8080.app.github.dev"
        preview = "https://" + host
        data = dict(email="preview@example.org", password="local-test-phrase")
        headers = {"Origin": "http://localhost:8080", "X-Mola": "1",
                   "Sec-Fetch-Site": "same-origin"}
        client = TestClient(app, base_url=preview)

        def register(h):
            return client.post("/api/register", headers=h, json=data).status_code

        self.assertEqual(register(headers), 403)
        with patch.dict(os.environ, ORIGIN=preview):
            for change in ({"Host": "another-8080.app.github.dev"},
                           {"Origin": "https://untrusted.example"},
                           {"Origin": "http://localhost:3000"},
                           {"Sec-Fetch-Site": "cross-site"},
                           {"Sec-Fetch-Site": "same-site"}):
                self.assertEqual(register(headers | change), 403)
            for key in headers:
                self.assertEqual(register({k: v for k, v in headers.items() if k != key}), 403)
            self.assertEqual(register(list(headers.items()) + [("Origin", preview)]), 403)
            self.assertEqual(register(headers), 200)
            login = client.post("/api/login", json=data,
                                headers=headers | {"Origin": "https://localhost:8080"})
            self.assertEqual(login.status_code, 200)
            self.assertEqual(client.get("/api/me").status_code, 200)

    def test_forwarded_local_host(self):
        from unittest.mock import patch
        preview = "https://example-8080.app.github.dev"
        headers = {"Origin": "http://localhost:8080", "Host": "localhost:8080",
                   "X-Mola": "1", "Sec-Fetch-Site": "same-origin", "X-Mola-Preview": preview}
        data = dict(email="forwarded@example.org", password="local-test-phrase")
        client = TestClient(app, base_url=preview)

        def register(h):
            return client.post("/api/register", headers=h, json=data)

        self.assertEqual(register(headers).status_code, 403)
        with patch.dict(os.environ, ORIGIN=preview):
            for key, value, reason in [
                ("Origin", "null", "origin"), ("Host", "other.test", "host"),
                ("X-Mola", "", "client"), ("Sec-Fetch-Site", "cross-site", "context"),
                ("X-Mola-Preview", "https://other-8080.app.github.dev", "preview")
            ]:
                response = register(headers | {key: value})
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["reason"], reason)
            for key in ("Origin", "X-Mola-Preview", "Sec-Fetch-Site", "X-Mola"):
                self.assertEqual(register({k: v for k, v in headers.items() if k != key}).status_code, 403)
            self.assertEqual(register(list(headers.items()) + [("X-Mola-Preview", preview)]).status_code, 403)
            self.assertEqual(register(headers).status_code, 200)
            self.assertEqual(client.post("/api/login", headers=headers, json=data).status_code, 200)
            self.assertEqual(client.get("/api/me").status_code, 200)

    def test_session(self):
        c = self.a
        self.assertEqual(c.get("/api/me").json()["role"],"customer")
        self.assertEqual(c.post("/api/logout",headers={"Origin":"https://other.test"}).status_code,403)
        self.assertTrue(c.post("/api/logout").is_success)
        self.assertEqual(c.get("/api/me").status_code,401)

    def funded(self):
        from PIL import Image
        from io import BytesIO
        data = BytesIO()
        Image.new("RGB",(64,64),"blue").save(data,"PNG")
        c = self.a
        key = c.post("/api/assets",files={"file":("a.png",data.getvalue(),"image/png")}).json()["id"]
        # Simulate a pending record created by the previous release.
        from db import now, uid
        payment = uid()
        owner = c.get("/api/me").json()["id"]
        with transaction() as d:
            d.run("""INSERT INTO payments(id,owner,reference,proof,credits,created)
                  VALUES(:i,:o,'TEST001',:p,10,:n)""", i=payment,o=owner,p=key,n=now())
        route = "/api/admin/payment/"+payment+"?approve=true"
        assert c.post(route).status_code==403
        b = self.account("b")
        assert b.get("/api/assets/"+key).status_code==404
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='b@example.org'")
        assert b.post(route).is_success
        assert b.post(route).status_code==409
        assert c.get("/api/me").json()["balance"]==10
        return key

    def test_topup_review(self):
        from PIL import Image
        from io import BytesIO
        import retention
        buffer = BytesIO()
        Image.new("RGB",(40,40),"teal").save(buffer,"PNG")
        def send(ref="demo-421", pack="50", method="kbzpay", client=self.a, data=buffer.getvalue()):
            return client.post("/api/topups", data=dict(reference=ref, credits=pack, method=method),
                               files={"file":("test.png",data,"image/png")})
        admin = self.account("review")
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='review@example.org'")
        self.assertEqual(send(client=admin).status_code,403)
        self.assertEqual(send(pack="51").status_code,422)
        self.assertEqual(send(method="usdt").status_code,422)
        self.assertEqual(send(data=b"bad").status_code,422)
        payment = send().json()["id"]
        self.assertEqual(send(ref=" DEMO-421 ",method="wavepay").status_code,409)
        studio = self.a.get("/api/studio").json()
        self.assertEqual(studio["assets"],[])
        self.assertEqual(studio["payments"][0]["status"],"pending")
        proof = studio["payments"][0]["proof"]
        self.assertEqual(self.a.get("/api/assets/"+proof).status_code,404)
        self.assertEqual(self.a.get("/api/admin/proof/"+payment).status_code,403)
        self.assertEqual(admin.get("/api/admin/proof/"+payment).status_code,200)
        pending = admin.get("/api/admin").json()["payments"][0]
        self.assertEqual((pending["email"],pending["method"]),("a@example.org","kbzpay"))
        route = "/api/admin/payment/"+payment+"?approve=true"
        check = dict(reference="DEMO-421",amount_mmk=25000,verified=True)
        self.assertEqual(self.a.post(route,json=check).status_code,403)
        for change in (dict(verified=False),dict(amount_mmk=1),dict(reference="wrong")):
            self.assertEqual(admin.post(route,json={**check,**change}).status_code,422)
        self.assertEqual(self.a.get("/api/me").json()["balance"],0)
        self.assertTrue(admin.post(route,json=check).is_success)
        self.assertEqual(admin.post(route,json=check).status_code,409)
        wave = send("demo-422",method="wavepay").json()["id"]
        self.assertTrue(admin.post("/api/admin/payment/"+wave+"?approve=false").is_success)
        self.assertEqual(self.a.get("/api/me").json()["balance"],50)
        with transaction() as d:
            d.run("UPDATE assets SET created=1")
        self.assertEqual(retention.purge(),2)
        self.assertEqual(admin.get("/api/admin/proof/"+payment).status_code,410)

    def test_payment(self):
        self.funded()
        self.assertEqual(self.a.post("/api/assets",files={"file":("x.png",b"bad","image/png")}).status_code,422)

    def test_delete_image_asset(self):
        import storage
        from PIL import Image
        from io import BytesIO
        data = BytesIO()
        Image.new("RGB",(32,24),"green").save(data,"PNG")
        key = self.a.post("/api/assets",files={"file":("photo.png",data.getvalue(),"image/png")}).json()["id"]
        path = storage.path(key)
        self.assertTrue(path.exists())
        response = self.a.delete("/api/assets/"+key)
        self.assertEqual(response.status_code,200)
        self.assertFalse(path.exists())
        self.assertEqual(self.a.get("/api/assets/"+key).status_code,410)
        self.assertNotIn(key,[item["id"] for item in self.a.get("/api/studio").json()["assets"]])

    def test_delete_video_asset(self):
        import storage
        from db import now, uid, transaction
        key = uid()
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as db:
            db.run("INSERT INTO assets VALUES(:i,:o,'video',:s,:n)",
                   i=key,o=owner,s=16,n=now())
        storage.path(key).write_bytes(b"test-video")
        response = self.a.delete("/api/assets/"+key)
        self.assertEqual(response.status_code,200)
        self.assertFalse(storage.path(key).exists())
        self.assertEqual(self.a.get("/api/assets/"+key).status_code,410)

    def test_delete_rejects_payment_proofs(self):
        key = self.funded()
        self.assertEqual(self.a.delete("/api/assets/"+key).status_code,409)
        self.assertTrue(self.a.get("/api/assets/"+key).is_success)

    def test_delete_rejects_active_storyboard_images(self):
        self.funded()
        from db import uid
        from PIL import Image
        from io import BytesIO
        data = BytesIO()
        Image.new("RGB",(32,24),"green").save(data,"PNG")
        key = self.a.post("/api/assets",files={"file":("photo.png",data.getvalue(),"image/png")}).json()["id"]
        project = self.a.post("/api/projects",json={"name":"active export"}).json()["id"]
        job = dict(key=uid(),project=project,prompt="test",images=[key],seconds=1)
        self.assertTrue(self.a.post("/api/jobs",json=job).is_success)
        self.assertEqual(self.a.delete("/api/assets/"+key).status_code,409)
        self.assertTrue(self.a.get("/api/assets/"+key).is_success)

    def test_delete_is_owner_scoped_and_remote(self):
        from unittest.mock import patch
        from db import now, uid, transaction
        key = uid()
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as db:
            db.run("INSERT INTO assets VALUES(:i,:o,'video',:s,:n)",
                   i=key,o=owner,s=16,n=now())
        other = self.account("delete-outsider")
        self.assertEqual(other.delete("/api/assets/"+key).status_code,404)
        with patch("storage.remote",return_value="test-bucket"), \
             patch("storage.client") as client:
            response = self.a.delete("/api/assets/"+key)
        self.assertEqual(response.status_code,200)
        client.return_value.delete_object.assert_called_once_with(Bucket="test-bucket",Key=key)

    def test_image_preview_is_inline_and_private(self):
        key = self.funded()
        response = self.a.get("/api/assets/" + key + "/preview")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/jpeg")
        self.assertNotIn("attachment", response.headers.get("content-disposition", "").lower())
        other = self.account("preview-outsider")
        self.assertEqual(other.get("/api/assets/" + key + "/preview").status_code, 404)

    def test_remote_image_preview_uses_inline_response(self):
        from unittest.mock import patch
        key = self.funded()
        with patch("storage.remote", return_value="test-bucket"), \
             patch("storage.signed", return_value="https://storage.example/image") as signed:
            response = self.a.get("/api/assets/" + key + "/preview", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        signed.assert_called_once_with(key, 90, inline=True, content_type="image/jpeg")

    def test_remote_video_preview_uses_inline_response(self):
        from unittest.mock import patch
        from db import now, uid, transaction
        key = uid()
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as db:
            db.run("INSERT INTO assets VALUES(:i,:o,'video',:s,:n)",
                   i=key,o=owner,s=16,n=now())
        with patch("storage.remote", return_value="test-bucket"), \
             patch("storage.signed", return_value="https://storage.example/video") as signed:
            response = self.a.get("/api/assets/" + key + "/preview", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        signed.assert_called_once_with(key, 90, inline=True, content_type="video/mp4")

    def test_signed_image_preview_sets_inline_content_type(self):
        from unittest.mock import patch
        import storage
        with patch("storage.remote", return_value="test-bucket"), \
             patch("storage.client") as client:
            storage.signed("image-key", 90, inline=True, content_type="image/jpeg")
        params = client.return_value.generate_presigned_url.call_args.kwargs["Params"]
        self.assertEqual(params["ResponseContentDisposition"], "inline")
        self.assertEqual(params["ResponseContentType"], "image/jpeg")

    def test_signed_video_preview_sets_inline_content_type(self):
        from unittest.mock import patch
        import storage
        with patch("storage.remote", return_value="test-bucket"), \
             patch("storage.client") as client:
            storage.signed("video-key", 90, inline=True, content_type="video/mp4")
        params = client.return_value.generate_presigned_url.call_args.kwargs["Params"]
        self.assertEqual(params["ResponseContentDisposition"], "inline")
        self.assertEqual(params["ResponseContentType"], "video/mp4")

    def enqueue(self, frame_ratio=None):
        from db import uid
        key = self.funded()
        project = self.a.post("/api/projects",json={"name":"test"}).json()["id"]
        data = dict(key=uid(),project=project,prompt="morning",images=[key,key],seconds=1)
        if frame_ratio is not None:
            data["frame_ratio"] = frame_ratio
        first = self.a.post("/api/jobs",json=data).json()["id"]
        assert self.a.post("/api/jobs",json=data).json()["id"]==first
        assert self.a.get("/api/me").json()["reserved"]==1

    def video_dimensions(self, data):
        import json
        import subprocess
        streams = json.loads(subprocess.check_output(
            ["ffprobe","-v","error","-show_streams","-of","json","-i","pipe:0"],
            input=data))["streams"]
        return streams[0]["width"], streams[0]["height"]

    def test_render(self):
        from unittest.mock import patch
        from worker import report_progress, tick
        self.enqueue()
        observed = []

        def record(row, percent):
            report_progress(row, percent)
            observed.append(self.a.get("/api/studio").json()["jobs"][0]["progress"])

        with patch("worker.report_progress", side_effect=record):
            self.assertTrue(tick())
        self.assertEqual(observed, [45, 90])
        job = self.a.get("/api/studio").json()["jobs"][0]
        self.assertEqual(job["status"],"complete")
        self.assertEqual(job["progress"], 100)
        video = self.a.get("/api/assets/"+job["result"])
        self.assertEqual(video.content[4:8],b"ftyp")
        self.assertEqual(self.video_dimensions(video.content),(1280,720))
        preview = self.a.get("/api/assets/"+job["result"]+"/preview")
        self.assertEqual(preview.status_code,200)
        self.assertEqual(preview.headers["content-type"],"video/mp4")
        self.assertNotIn("attachment",preview.headers.get("content-disposition","").lower())
        self.assertEqual(preview.content[4:8],b"ftyp")
        ranged = self.a.get("/api/assets/"+job["result"]+"/preview",
                            headers={"Range":"bytes=0-31"})
        self.assertEqual(ranged.status_code,206)
        self.assertEqual(len(ranged.content),32)
        self.assertRegex(ranged.headers["content-range"],r"bytes 0-31/\d+")
        self.assertEqual(self.a.get("/api/me").json()["balance"],9)
        outsider = self.account("video-outsider")
        self.assertEqual(outsider.get("/api/assets/"+job["result"]+"/preview").status_code,404)

    def test_portrait_render(self):
        from worker import tick
        self.enqueue("9:16")
        self.assertTrue(tick())
        job = self.a.get("/api/studio").json()["jobs"][0]
        self.assertEqual(job["status"],"complete")
        video = self.a.get("/api/assets/"+job["result"])
        self.assertEqual(video.status_code,200)
        self.assertEqual(self.video_dimensions(video.content),(720,1280))

    def test_rejects_unsupported_frame_ratio(self):
        from db import uid
        image = self.funded()
        project = self.a.post("/api/projects",json={"name":"test"}).json()["id"]
        data = dict(key=uid(),project=project,prompt="morning",images=[image],seconds=1,
                    frame_ratio="1:1")
        before = self.a.get("/api/me").json()
        response = self.a.post("/api/jobs",json=data)
        self.assertEqual(response.status_code,422)
        after = self.a.get("/api/me").json()
        self.assertEqual(after["reserved"],before["reserved"])

    def test_recovery(self):
        from worker import claim,finish
        self.enqueue()
        stale = claim()
        self.assertIsNone(claim())
        with transaction() as d:
            d.run("UPDATE jobs SET lease=0")
        row = claim()
        finish(stale,b"stale")
        finish(row,None)
        finish(claim(),None)
        self.assertIsNone(claim())
        me = self.a.get("/api/me").json()
        self.assertEqual((me["balance"],me["reserved"]),(10,0))

    def test_budget(self):
        from db import uid
        from providers import reserve,reconcile,ComfyPod,FalQueue
        from unittest.mock import Mock
        transport = Mock()
        transport.post.side_effect = TimeoutError
        key = uid()
        with self.assertRaises(PermissionError):
            ComfyPod(transport).submit({})
        with self.assertRaises(TimeoutError):
            FalQueue(transport).submit(key,"clouds",200)
        with self.assertRaises(ValueError):
            FalQueue(transport).submit(key,"clouds",200)
        self.assertEqual(transport.post.call_count,1)
        for _ in range(8):
            reserve(uid(),200)
        with self.assertRaises(ValueError):
            reserve(uid(),1)
        reconcile(key,199)
        reserve(uid(),200)
        with self.assertRaises(ValueError):
            reconcile(key,0)
        with transaction() as d:
            b = d.one("SELECT * FROM provider_budgets")
            self.assertEqual(b["spent"]+b["reserved"],1999)

    def test_concurrent_reservations(self):
        from concurrent.futures import ThreadPoolExecutor
        from main import credit, HTTPException
        key = self.funded()
        owner = self.a.get("/api/me").json()["id"]

        def spend(i):
            try:
                with transaction() as d:
                    credit(d,owner,"reserve:"+str(i),0,1)
                return 1
            except HTTPException:
                return 0

        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(sum(pool.map(spend,range(15))),10)
        self.assertEqual(self.a.get("/api/me").json()["reserved"],10)
        self.assertTrue(self.a.get("/api/assets/"+key).is_success)

    def test_suspension_and_character_isolation(self):
        c = self.account("other")
        item = c.post("/api/characters",json={"name":"Sara","bible":"red scarf"})
        self.assertTrue(item.is_success)
        self.assertEqual(self.a.get("/api/studio").json()["characters"],[])
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
        key = c.get("/api/me").json()["id"]
        self.assertTrue(self.a.post("/api/admin/suspend/"+key+"?block=true").is_success)
        self.assertEqual(c.get("/api/studio").status_code,401)

    def test_bad_password(self):
        data = {"email":"a@example.org","password":"different-passphrase"}
        self.assertEqual(self.a.post("/api/login",json=data).status_code,401)

    def wav(self, rate=16000, duration=1):
        import wave
        from io import BytesIO
        buffer = BytesIO()
        with wave.open(buffer, "wb") as stream:
            stream.setparams((1, 2, rate, 0, "NONE", "uncompressed"))
            stream.writeframes(b"\x00\x10\x00\xf0" * (rate * duration // 2))
        return buffer.getvalue()

    def test_audio_validation(self):
        from storage import wav_bytes
        for bad in (b"not audio", self.wav()[:-4], self.wav(8000,181), self.wav(5000)):
            with self.assertRaises(ValueError):
                wav_bytes(bad)
        response = self.a.post("/api/assets", files={"file":("x.wav", b"bad", "audio/wav")})
        self.assertEqual(response.status_code,422)

    def test_captioned_mix(self):
        from worker import tick
        from db import uid
        image = self.funded()
        c = self.a
        wav = self.wav()
        track = c.post("/api/assets",files={"file":("v.wav",wav,"audio/wav")}).json()["id"]
        self.assertEqual(c.get("/api/assets/"+track).content,wav)
        other = self.account("outsider")
        self.assertEqual(other.get("/api/assets/"+track).status_code,404)
        foreign = other.post("/api/assets",files={"file":("o.wav",wav,"audio/wav")}).json()["id"]
        project = c.post("/api/projects",json={"name":"Lake"}).json()["id"]
        data = dict(key=uid(),project=project,prompt="lake",images=[image,image],seconds=1,
                    voice=track,music=track,durations=[1,2],captions=["မင်္ဂလာပါ", "Good morning"])
        for change,code in [({"durations":[1]},422),({"durations":[0,11]},422),({"music":foreign},404),({"voice":image},422),
                            ({"captions":["{bad}"]},422),({"captions":["x"]*3},422)]:
            self.assertEqual(c.post("/api/jobs",json={**data,**change}).status_code,code)
        self.assertEqual(c.get("/api/me").json()["reserved"],0)
        self.assertTrue(c.post("/api/jobs",json=data).is_success)
        self.assertTrue(tick())
        self.assertEqual(c.get("/api/studio").json()["jobs"][0]["status"],"complete")

    def test_reset_revokes_sessions_and_rotates_code(self):
        c = self.a
        first = c.post("/api/recovery",json={"password":"local-test-phrase"}).json()["recovery"]
        login = {"email":"a@example.org","password":"new-account-phrase"}
        payload = {**login,"code":first}
        with transaction() as d:
            stored = d.one("SELECT recovery_hash FROM users")["recovery_hash"]
            self.assertNotEqual(stored,first)
        self.assertEqual(c.post("/api/reset",json={**payload,"code":"b"*43}).status_code,401)
        self.assertEqual(c.get("/api/me").status_code,200)
        next_code = c.post("/api/reset",json=payload).json()["recovery"]
        self.assertNotEqual(first,next_code)
        self.assertEqual(c.get("/api/me").status_code,401)
        self.assertEqual(c.post("/api/reset",json=payload).status_code,401)
        self.assertEqual(c.post("/api/login",json={**login,"password":"local-test-phrase"}).status_code,401)
        self.assertTrue(c.post("/api/login",json=login).is_success)
        self.assertNotIn("recovery", c.get("/api/me").text)

    def test_invoice_review(self):
        from db import uid
        from providers import reserve
        key = uid()
        reserve(key, 150)
        route = "/api/admin/reconcile/" + key
        invoice = {"cents": 170, "confirmed": True}
        self.assertEqual(self.a.post(route, json=invoice).status_code, 403)
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
        for invalid in ({"confirmed": False}, {"cents": -1}, {"cents": True}):
            self.assertEqual(self.a.post(route, json={**invoice, **invalid}).status_code, 422)
        self.assertEqual(self.a.get("/api/admin").json()["unsettled"][0]["id"], key)
        self.assertEqual(self.a.post(route, json=invoice).status_code, 200)
        self.assertEqual(self.a.post(route, json=invoice).status_code, 409)
        info = self.a.get("/api/admin").json()
        self.assertEqual(info["unsettled"], [])
        self.assertEqual(info["usage"][0]["cents"], 170)
        self.assertEqual(info["budgets"][0]["reserved"], 0)
        self.assertEqual(info["budgets"][0]["spent"], 170)
        self.assertEqual([a["target"] for a in info["audit"] if a["action"] == "provider invoice settled"], [key])

    def test_wan_trial_reserves_before_submission(self):
        from unittest.mock import patch
        from kie_trial import create
        from kie_worker import TRIAL, tick

        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
        with (patch("storage.remote", return_value="test-bucket"), patch("storage.client"),
              patch("storage.put"), patch("storage.read", return_value=b"image"),
              patch("storage.signed", return_value="https://signed.invalid/example"),
              patch("kie.balance", return_value=40), patch("kie.submit", return_value="task") as submit):
            create(40)
            self.assertTrue(tick(trial=True))
            submit.assert_called_once()
        with transaction() as d:
            row = d.one("SELECT * FROM provider_requests WHERE id=:i", i=TRIAL)
            self.assertEqual((row["estimate"], row["status"], row["external_id"]), (20, "submitted", "task"))
            self.assertEqual(d.one("SELECT status FROM jobs WHERE id=:i", i=TRIAL)["status"], "kie_waiting")

    def test_provider_hold_rollback(self):
        from providers import reserve_in
        from db import uid
        key = uid()
        with self.assertRaises(RuntimeError):
            with transaction() as d:
                reserve_in(d, key, 20)
                raise RuntimeError("Job transition failed")
        with transaction() as d:
            self.assertIsNone(d.one("SELECT id FROM provider_requests WHERE id=:i", i=key))
            reserve_in(d, key, 20)
            with self.assertRaisesRegex(ValueError, "Already submitted"):
                reserve_in(d, key, 20)
        with transaction() as d:
            self.assertEqual(d.one("SELECT reserved FROM provider_budgets")["reserved"], 20)

    def test_concurrent_provider_budget(self):
        from concurrent.futures import ThreadPoolExecutor
        from db import uid
        from providers import reserve

        def attempt(_):
            try:
                reserve(uid(), 200)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(16))), 9)
        with transaction() as d:
            self.assertEqual(d.one("SELECT reserved FROM provider_budgets")["reserved"], 1800)

    def test_maintenance(self):
        from maintenance import sweep
        from providers import reserve, reconcile
        from db import uid
        self.funded()
        key = uid()
        reserve(key, 75)
        with transaction() as d:
            d.run("UPDATE sessions SET expires=0 WHERE owner IN (SELECT id FROM users WHERE role='admin')")
        self.assertEqual(sweep(), {"expired_sessions": 1, "wallet_mismatches": 0,
                                   "budget_mismatches": 0, "pending_invoices": 1})
        self.assertEqual(self.a.get("/api/me").status_code, 200)
        reconcile(key, 62)
        self.assertEqual(sweep()["budget_mismatches"], 0)
        with transaction() as d:
            d.run("UPDATE wallets SET balance=11 WHERE balance=10")
            d.run("UPDATE provider_budgets SET spent=63")
        for _ in range(2):
            self.assertEqual(sweep(), {"expired_sessions": 0, "wallet_mismatches": 1,
                                       "budget_mismatches": 1, "pending_invoices": 0})

    def test_suspended_during_verification(self):
        from unittest.mock import patch
        from main import check_password

        def suspend_after_check(row, password):
            check_password(row, password)
            with transaction() as d:
                d.run("UPDATE users SET suspended=1 WHERE id=:i", i=row["id"])

        with patch("main.check_password", suspend_after_check):
            credentials = {"email": "a@example.org", "password": "local-test-phrase"}
            self.assertEqual(self.a.post("/api/login", json=credentials).status_code, 401)
        with transaction() as d:
            self.assertEqual(d.one("SELECT count(*) AS n FROM sessions")["n"], 1)

    def test_retention(self):
        import retention
        import storage
        from worker import tick
        from unittest.mock import patch
        self.enqueue()
        self.assertTrue(tick())
        audio = self.a.post("/api/assets", files={"file": ("v.wav", self.wav(), "audio/wav")}).json()["id"]
        studio = self.a.get("/api/studio").json()
        photo = studio["payments"][0]["proof"]
        video = studio["jobs"][0]["result"]
        cutoff = 2000000000
        with transaction() as d:
            d.run("UPDATE assets SET created=:c", c=cutoff-retention.LIFETIME)
        with patch("retention.now", return_value=cutoff-1):
            self.assertEqual(retention.purge(), 0)
            self.assertEqual(self.a.get("/api/assets/"+photo).status_code, 200)
        with patch("retention.now", return_value=cutoff):
            for key in (photo, video):
                self.assertEqual(self.a.get("/api/assets/"+key).status_code, 410)
            self.assertEqual(retention.purge(), 2)
            self.assertEqual(retention.purge(), 0)
            for key in (photo, video):
                self.assertFalse(storage.path(key).exists())
            self.assertEqual(self.a.get("/api/assets/"+audio).status_code, 200)
            data = self.a.get("/api/studio").json()
            self.assertEqual([a["id"] for a in data["assets"]], [audio])
            self.assertIsNone(data["jobs"][0]["result"])
            self.assertEqual(data["payments"][0]["status"], "approved")
            self.assertIsNone(data["payments"][0]["proof"])

    def test_remote_retention_retry(self):
        from unittest.mock import patch
        import retention
        key = self.funded()
        with transaction() as d:
            d.run("UPDATE assets SET created=0")
        with patch("storage.remote", return_value="test-bucket"), patch("storage.client") as client:
            delete = client.return_value.delete_object
            delete.side_effect = [TimeoutError(), {}]
            with self.assertLogs(level="ERROR"):
                self.assertEqual(retention.purge(), 0)
            self.assertEqual(retention.purge(), 1)
            delete.assert_called_with(Bucket="test-bucket", Key=key)
            self.assertEqual(retention.purge(), 0)

    def test_manual_transactions(self):
        c = self.a
        self.assertEqual(c.post("/api/payments", json={}).status_code, 404)
        owner = c.get("/api/me").json()["id"]
        route = "/api/admin/manual/" + owner
        data = dict(reference="Demo-001", amount_mmk=15000, delta=12, confirmed=True)
        self.assertEqual(c.post(route, json=data).status_code, 403)
        admin = self.account("operator")
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='operator@example.org'")
        self.assertEqual(admin.post(route, json={**data,"confirmed":False}).status_code, 422)
        self.assertEqual(admin.post(route, json=data).status_code, 200)
        self.assertEqual(admin.post(route, json={**data,"reference":"DEMO-001"}).status_code, 409)
        with transaction() as d:
            from main import credit
            credit(d, owner, "test-reserve", 0, 3)
        debit = dict(reference="Demo-002", amount_mmk=0, delta=-10, confirmed=True)
        self.assertEqual(admin.post(route, json=debit).status_code, 409)
        self.assertEqual(admin.post(route, json={**debit,"delta":-9}).status_code, 200)
        self.assertEqual(c.get("/api/me").json()["balance"], 3)
        self.assertEqual(len(c.get("/api/studio").json()["manual"]), 2)
        self.assertEqual(admin.get("/api/studio").json()["manual"], [])
        overview = admin.get("/api/admin").json()
        self.assertEqual(len(overview["manual"]), 2)
        self.assertEqual(len([a for a in overview["audit"] if a["action"]=="manual credit adjustment"]), 2)

    def pilot_job(self):
        from db import uid
        photo = self.funded()
        project = self.a.post("/api/projects",json={"name":"AI"}).json()["id"]
        data = dict(project=project, images=[photo], key=uid(), seconds=5,
                    ai_consent=True, prompt="Slow camera pan", frame_ratio="9:16")
        self.assertEqual(self.a.post("/api/jobs",json=data).status_code,403)
        with transaction() as db:
            db.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
        return data

    def test_ai_video(self):
        import httpx
        import subprocess
        from db import uid
        from unittest.mock import patch
        from worker import tick
        data = self.pilot_job()
        with patch.dict(os.environ,MOLA_AI_VIDEO="0"):
            self.assertEqual(self.a.post("/api/jobs",json=data).status_code,403)
        external = uid()
        movie = Path(self.temp.name)/"test.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=180x320:rate=24",
                        "-t","5","-c:v","libx264",str(movie)],check=True)
        def response(body):
            return httpx.Response(200,json=body,request=httpx.Request("GET","https://queue.fal.run"))
        with patch.dict(os.environ,MOLA_AI_VIDEO="1",FAL_CONFIGURED="1",FAL_KEY="fake"):
            for invalid in (dict(images=data["images"]*2),dict(prompt=" "),dict(seconds=6),
                            dict(durations=[4]),dict(ai_consent="true")):
                self.assertEqual(self.a.post("/api/jobs",json=data|invalid).status_code,422)
            job = self.a.post("/api/jobs",json=data).json()["id"]
            self.assertEqual(self.a.post("/api/jobs",json=data).json()["id"],job)
            with patch("ai_video.httpx.Client") as factory, patch("ai_video.httpx.stream") as stream:
                api = factory.return_value.__enter__.return_value
                api.post.return_value = response({"request_id":external})
                api.get.side_effect = [TimeoutError(),response({"status":"COMPLETED"}),
                                       response({"video":{"url":"https://v3.fal.media/video.mp4"}})]
                cdn = stream.return_value.__enter__.return_value
                cdn.iter_raw.return_value = [movie.read_bytes()]
                self.assertTrue(tick())
                self.assertTrue(tick())
                api.post.assert_called_once()
                payload = api.post.call_args.kwargs["json"]
                self.assertTrue(payload["image_url"].startswith("data:image/jpeg;base64,"))
                self.assertEqual(payload["duration"],"5")
                self.assertEqual(api.get.call_args.args[0],"/fal-ai/wan-25-preview/requests/"+external)
                self.assertNotIn("Authorization",stream.call_args.kwargs["headers"])
        result = self.a.get("/api/studio").json()["jobs"][0]
        self.assertEqual(result["status"],"complete")
        self.assertEqual(self.video_dimensions(self.a.get("/api/assets/"+result["result"]).content),(720,1280))
        self.assertEqual(self.a.get("/api/me").json()["balance"],9)

    def test_ai_unknown_receipt(self):
        from unittest.mock import patch
        from worker import tick
        from ai_video import download
        for unsafe_url in ["http://fal.media/x","https://fal.media.invalid/x","https://localhost/x"]:
            with self.assertRaises(ValueError):
                download(unsafe_url,None)
        data = self.pilot_job()
        with patch.dict(os.environ,MOLA_AI_VIDEO="1",FAL_CONFIGURED="1",FAL_KEY="fake"):
            job = self.a.post("/api/jobs",json=data).json()["id"]
            with patch("ai_video.httpx.Client") as factory:
                api = factory.return_value.__enter__.return_value
                api.post.side_effect = TimeoutError()
                for _ in range(3):
                    self.assertTrue(tick())
                api.post.assert_called_once()
        with transaction() as db:
            hold = db.one("SELECT * FROM provider_requests WHERE id=:i",i=job)
            self.assertEqual((hold["status"],hold["estimate"]),("uncertain",50))
        wallet = self.a.get("/api/me").json()
        self.assertEqual((wallet["balance"],wallet["reserved"]),(10,0))

    def test_admin_free_wan(self):
        from db import uid
        from unittest.mock import patch
        from kie_worker import tick
        project = self.a.post("/api/projects", json={"name":"Wan"}).json()["id"]
        data = dict(project=project, key=uid(), prompt="Clouds over a lake", audio=True)
        route = "/api/admin/wan"
        with patch.dict(os.environ, KIE_ENABLED="1", MOLA_ADMIN_FREE="1"), patch("storage.remote", return_value="bucket"):
            self.assertFalse(self.a.get("/api/me").json()["admin_free"])
            self.assertEqual(self.a.post(route, json=data).status_code, 403)
            with transaction() as d:
                d.run("UPDATE users SET role='admin' WHERE email='a@example.org'")
            with patch.dict(os.environ, MOLA_ADMIN_FREE="0"):
                self.assertEqual(self.a.post(route, json=data).status_code, 409)
            self.assertTrue(self.a.get("/api/me").json()["admin_free"])
            job = self.a.post(route, json=data).json()["id"]
            with patch.dict(os.environ, MOLA_ADMIN_FREE="0"):
                self.assertEqual(self.a.post(route, json=data).json()["id"], job)
            with patch("kie.balance", return_value=80), patch("kie.submit", return_value="mock-id") as submit:
                self.assertTrue(tick())
                submit.assert_called_once()
            with transaction() as d:
                hold = d.one("SELECT estimate,status FROM provider_requests WHERE id=:i", i=job)
                self.assertEqual(hold, {"estimate":35, "status":"submitted"})
                d.run("UPDATE jobs SET lease=0 WHERE id=:i", i=job)
            with patch("kie.poll", return_value=False):
                self.assertTrue(tick())
            with transaction() as d:
                self.assertEqual(d.one("SELECT status FROM jobs WHERE id=:i", i=job)["status"], "failed")
                self.assertIsNone(d.one("SELECT id FROM wallet_transactions"))

    def test_admin_free_exports(self):
        from db import uid
        from main import store_asset
        from worker import claim, finish
        from unittest.mock import patch
        owner = self.a.get("/api/me").json()["id"]
        project = self.a.post("/api/projects", json={"name":"Test"}).json()["id"]
        with transaction() as d:
            image = store_asset(d, owner, "image", b"test")
        data = dict(project=project, images=[image], seconds=5, prompt="Pan left", key=uid())
        with patch.dict(os.environ, MOLA_ADMIN_FREE="1", MOLA_AI_VIDEO="1", FAL_CONFIGURED="1"):
            self.assertEqual(self.a.post("/api/jobs", json=dict(data, admin_free=True)).status_code, 422)
            self.assertEqual(self.a.post("/api/jobs", json=data).status_code, 409)
            with transaction() as d:
                d.run("UPDATE users SET role='admin' WHERE id=:i", i=owner)
            job = self.a.post("/api/jobs", json=data).json()["id"]
            with patch.dict(os.environ, MOLA_ADMIN_FREE="0"):
                self.assertEqual(self.a.post("/api/jobs", json=data).json()["id"], job)
                finish(claim(), b"video")
            fal = self.a.post("/api/jobs", json=dict(data, key=uid(), ai_consent=True)).json()["id"]
            for _ in range(3):
                finish(claim(), None)
            with transaction() as d:
                self.assertEqual(d.one("SELECT status FROM jobs WHERE id=:i", i=job)["status"], "complete")
                self.assertEqual(d.one("SELECT status FROM jobs WHERE id=:i", i=fal)["status"], "failed")
                self.assertIsNone(d.one("SELECT id FROM wallet_transactions"))

    def test_wavespeed_admin_generation(self):
        from unittest.mock import patch
        from db import uid
        from main import store_asset
        from kie_worker import tick
        route = "/api/admin/wan"
        owner = self.a.get("/api/me").json()["id"]
        project = self.a.post("/api/projects", json={"name":"Eco"}).json()["id"]
        with transaction() as d:
            image = store_asset(d, owner, "image", b"source")
        body = dict(model="wan22", image=image, project=project, key=uid(), prompt="Slow pan")
        with (patch.dict(os.environ, WAVESPEED_ENABLED="1", WAVESPEED_CONFIGURED="1",
                         MOLA_ADMIN_FREE="1", KIE_ENABLED="1"),
              patch("storage.remote", return_value="bucket"), patch("storage.put"),
              patch("storage.read", return_value=b"source"),
              patch("storage.signed", return_value="https://signed.invalid/source"),
              patch("wavespeed.balance", return_value=1),
              patch("wavespeed.submit", return_value="task-22") as submit,
              patch("kie.submit") as kie_submit):
            self.assertEqual(self.a.post(route, json=body).status_code, 403)
            with transaction() as d:
                d.run("UPDATE users SET role='admin' WHERE id=:i", i=owner)
            with patch.dict(os.environ, WAVESPEED_ENABLED="0"):
                self.assertEqual(self.a.post(route, json=body).status_code, 503)
            self.assertTrue(self.a.get("/api/me").json()["wavespeed_enabled"])
            for invalid in (dict(audio=True), dict(image=None), dict(seconds=10), dict(model="other")):
                self.assertEqual(self.a.post(route, json=body|invalid).status_code, 422)
            job = self.a.post(route, json=body).json()["id"]
            self.assertEqual(self.a.post(route, json=body).json()["id"], job)
            self.assertFalse(tick())
            self.assertTrue(tick(wave=True))
            submit.assert_called_once_with({"prompt":"Slow pan", "image":"https://signed.invalid/source"})
            kie_submit.assert_not_called()
            with transaction() as d:
                hold = d.one("SELECT estimate,status FROM provider_requests WHERE id=:i", i=job)
                self.assertEqual(hold, {"estimate":5, "status":"submitted"})
                d.run("UPDATE jobs SET lease=0 WHERE id=:i", i=job)
            with patch("wavespeed.poll", return_value=b"video"), patch("wavespeed.validate"):
                self.assertTrue(tick(wave=True))
            with transaction() as d:
                row = d.one("SELECT result,status FROM jobs WHERE id=:i", i=job)
                self.assertEqual(row["status"], "complete")
                self.assertTrue(row["result"])
                self.assertIsNone(d.one("SELECT id FROM wallet_transactions"))
            submit.side_effect = TimeoutError()
            self.a.post(route, json=dict(body, key=uid())).raise_for_status()
            self.assertTrue(tick(wave=True))
            self.assertFalse(tick(wave=True))
            self.assertEqual(submit.call_count, 2)

    def test_creator_privacy_and_sessions(self):
        from main import store_asset
        other = self.account("viewer")
        owner = self.a.get("/api/me").json()["id"]
        path = "/api/admin/profiles"
        gallery = path + "/" + owner
        with transaction() as d:
            video = store_asset(d, owner, "video", b"movie")
            image = store_asset(d, owner, "image", b"private")
        self.assertEqual(other.get(path).status_code, 403)
        self.assertEqual(other.get(gallery).status_code, 403)
        self.assertEqual(other.get(gallery+"/videos/"+video).status_code, 403)
        project = self.a.post("/api/projects", json={"name":"Session"}).json()["id"]
        url = "/api/projects/"+project
        self.assertEqual(other.delete(url).status_code, 404)
        self.assertTrue(self.a.delete(url).is_success)
        self.assertFalse(self.a.get("/api/studio").json()["projects"])
        self.assertEqual(self.a.delete(url).status_code, 404)
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='viewer@example.org'")
        self.assertEqual(len(other.get(path).json()["rows"]), 2)
        self.assertEqual(other.get(path+"?q=a%40").json()["rows"][0]["id"], owner)
        self.assertEqual([v["id"] for v in other.get(gallery).json()["rows"]], [video])
        self.assertEqual(other.get(gallery+"/videos/"+image).status_code, 404)
        self.assertEqual(other.get(gallery+"/videos/"+video).content, b"movie")
        self.assertTrue(self.a.delete("/api/assets/"+video).is_success)
        self.assertFalse(other.get(gallery).json()["rows"])

    def test_customer_management(self):
        from db import uid, now
        from unittest.mock import patch
        owner = self.a.get("/api/me").json()["id"]
        admin = self.account("manager")
        aid = admin.get("/api/me").json()["id"]
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE id=:a", a=aid)
            d.run("UPDATE wallets SET balance=20 WHERE owner=:o", o=owner)
        path = "/api/admin/customers/"+owner
        limit = path+"/limit"
        self.assertEqual(self.a.get(path).status_code, 403)
        self.assertEqual(self.a.post(limit, json={"limit":1}).status_code, 403)
        self.assertEqual(admin.get("/api/admin/customers/"+aid).status_code, 404)
        self.assertEqual(admin.get("/api/admin/profiles?q="+owner).json()["rows"][0]["id"], owner)
        self.assertIsNone(admin.get(path).json()["limit"])
        for bad in (-1, True, "1"):
            self.assertEqual(admin.post(limit, json={"limit":bad}).status_code, 422)
        project = self.a.post("/api/projects", json={"name":"Draft"}).json()["id"]
        data = dict(project=project, key=uid(), prompt="Test movement", audio=True)
        with (patch.dict(os.environ, KIE_ENABLED="1", MOLA_CUSTOMER_WAN="1",
                         WAVESPEED_ENABLED="1", WAVESPEED_CONFIGURED="1"),
              patch("storage.remote", return_value="bucket")):
            self.assertTrue(admin.post(limit, json={"limit":1}).is_success)
            job = self.a.post("/api/wan", json=data).json()["id"]
            self.assertEqual(self.a.post("/api/wan", json=data).json()["id"], job)
            second = dict(data, key=uid(), prompt="Other movement")
            self.assertEqual(self.a.post("/api/wan", json=second).status_code, 429)
            with transaction() as d:
                d.run("INSERT INTO assets VALUES(:i,:o,'image',100,:t)", i=(image:=uid()), o=owner, t=now())
                d.run("INSERT INTO provider_budgets(month,spent) VALUES('test',40)")
                d.run("INSERT INTO provider_requests VALUES(:i,'test',40,NULL,'complete')", i=job)
                d.run("INSERT INTO provider_usage VALUES(:i,:j,40,:t)", i=uid(), j=job, t=now())
            wave = dict(project=project, model="wan22", image=image, key=uid(), prompt="Slow pan")
            self.assertEqual(self.a.post("/api/wan", json=wave).status_code, 429)
            report = admin.get(path).json()
            self.assertEqual((report["today"], report["reserved"], report["cents"]), (1,7,40))
            self.assertNotIn("payload", report["jobs"][0])
            self.assertEqual(report["jobs"][0]["source"], "KIE")
            self.assertEqual(admin.get(path+"?offset=10").json()["jobs"], [])
            from main import wan_today
            with transaction() as d:
                self.assertEqual(wan_today(d, owner, now()+86400), 0)
            self.assertTrue(admin.post(limit, json={"limit":0}).is_success)
            self.assertEqual(admin.get(path).json()["limit"], 0)
            self.assertTrue(admin.post(limit, json={"limit":None}).is_success)
            self.assertTrue(self.a.post("/api/wan", json=wave).is_success)
            self.assertEqual(admin.get(path).json()["today"], 2)

    def test_customer_wan_credits(self):
        from db import uid
        from unittest.mock import patch
        from kie_worker import tick
        owner = self.a.get("/api/me").json()["id"]
        project = self.a.post("/api/projects", json={"name":"Test"}).json()["id"]
        data = dict(project=project, key=uid(), prompt="x"*3000, audio=True)
        with (patch.dict(os.environ, KIE_ENABLED="1", MOLA_ADMIN_FREE="1", MOLA_CUSTOMER_WAN="0"),
              patch("storage.remote", return_value="bucket")):
            self.assertEqual(self.a.post("/api/wan", json=data).status_code, 403)
            os.environ["MOLA_CUSTOMER_WAN"] = "1"
            self.assertTrue(self.a.get("/api/me").json()["kie_enabled"])
            self.assertEqual(self.a.post("/api/admin/wan", json=data).status_code, 403)
            self.assertEqual(self.a.post("/api/wan", json=data).status_code, 409)
            with transaction() as d:
                d.run("UPDATE wallets SET balance=7 WHERE owner=:o", o=owner)
            job = self.a.post("/api/wan", json=data).json()["id"]
            self.assertEqual(self.a.post("/api/wan", json=data).json()["id"], job)
            self.assertEqual(self.a.get("/api/me").json()["reserved"], 7)
            self.assertEqual(self.a.delete("/api/projects/"+project).status_code, 409)
            with patch("kie.balance", return_value=90), patch("kie.submit", return_value="fake") as send:
                self.assertTrue(tick())
                send.assert_called_once()

    def test_provider_panel(self):
        from unittest.mock import patch
        import provider_panel as panel
        from wan_errors import ProviderError
        from db import uid, now
        import providers
        route = "/api/admin/providers"
        for path in ("check", "recover/"+uid()):
            self.assertEqual(self.a.post(route+"/"+path).status_code, 403)
        self.assertEqual(self.a.get(route).status_code, 403)
        pause = {"confirmed":True, "paused":True, "version":None}
        switch = route+"/switch/kie"
        self.assertEqual(self.a.post(switch, json=pause).status_code, 403)
        with transaction() as d:
            d.run("UPDATE users SET role='admin'")
        project = self.a.post("/api/projects", json={"name":"Studio"}).json()["id"]
        with (patch.dict(os.environ, MOLA_PROVIDER_DIR=self.temp.name, KIE_ENABLED="1"),
              patch("storage.remote", return_value="bucket"),
              patch("kie.balance", return_value=40), patch("wavespeed.balance", return_value=0.05),
              patch("kie.submit") as submit, patch("wavespeed.submit") as wave):
            for key in ("kie","wave"):
                panel.heartbeat(key, None)
            self.assertEqual(self.a.post(route+"/check").json()["requested"], ["kie","wave"])
            for key in ("kie","wave"):
                panel.heartbeat(key, None).join()
            info = self.a.get(route).json()
            self.assertEqual([card["clips"] for card in info["cards"][:2]], [1,1])
            with patch("kie.balance", side_effect=ProviderError(401)):
                panel.publish("kie")
            status = self.a.get(route).json()["cards"][0]
            self.assertEqual(status["status"], "Unauthorized")
            self.assertNotIn("balance", status)
            self.assertTrue(self.a.post(switch, json=pause).is_success)
            self.assertEqual(self.a.post(switch, json=pause).status_code, 409)
            self.assertFalse(self.a.get("/api/me").json()["kie_enabled"])
            body = dict(project=project, key=uid(), prompt="Clouds over a lake")
            self.assertEqual(self.a.post("/api/admin/wan", json=body).status_code, 503)
            version = self.a.get(route).json()["cards"][0]["version"]
            with patch("main.now", return_value=now()+2):
                self.assertTrue(self.a.post(switch, json=dict(pause, paused=False, version=version)).is_success)
            self.assertTrue(self.a.get("/api/me").json()["kie_enabled"])
            submit.assert_not_called()
            wave.assert_not_called()
            key = uid()
            providers.reserve(key, 20)
            self.assertEqual(self.a.get(route).json()["held"], 20)
            providers.reconcile(key, 16)
            totals = self.a.get(route).json()
            self.assertEqual((totals["today"],totals["monthly"],totals["held"]), (16,16,0))

    def test_recheck_without_rebilling(self):
        from unittest.mock import patch
        from db import uid
        from kie_worker import tick
        import provider_panel as panel
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as d:
            d.run("UPDATE wallets SET balance=10 WHERE owner=:o", o=owner)
        project = self.a.post("/api/projects", json={"name":"Video"}).json()["id"]
        with (patch.dict(os.environ, MOLA_PROVIDER_DIR=self.temp.name, KIE_ENABLED="1", MOLA_CUSTOMER_WAN="1"),
              patch("storage.remote", return_value="bucket"), patch("storage.put"),
              patch("kie.balance", return_value=80), patch("kie.submit", return_value="known") as submit,
              patch("kie.poll", return_value=b"film") as poll, patch("kie.validate")):
            body = dict(project=project, key=uid(), prompt="Morning sky")
            job = self.a.post("/api/wan", json=body).json()["id"]
            self.assertTrue(tick())
            with transaction() as d:
                d.run("UPDATE jobs SET created=0, lease=0 WHERE id=:i", i=job)
            self.assertTrue(tick())
            with transaction() as d:
                d.run("UPDATE users SET role='admin'")
            route = "/api/admin/providers/recover/"+job
            self.assertEqual(self.a.post(route).status_code, 503)
            panel.heartbeat("kie", None)
            self.assertEqual(self.a.post(route).status_code, 200)
            self.assertEqual(self.a.post(route).status_code, 409)
            self.assertTrue(tick())
            self.assertEqual(self.a.post(route).status_code, 409)
            submit.assert_called_once()
            poll.assert_called_once_with("known")
            with transaction() as d:
                self.assertEqual(d.one("SELECT balance,reserved FROM wallets"),dict(balance=10,reserved=0))
                self.assertEqual(d.one("SELECT status FROM jobs")["status"], "complete")
                self.assertEqual(len(d.rows("SELECT id FROM assets")), 1)

    def test_hold_is_owned_and_cannot_close_twice(self):
        from db import uid
        from main import credit, HTTPException
        owner = self.a.get("/api/me").json()["id"]
        other = self.account("holder").get("/api/me").json()["id"]
        first, second = uid(), uid()
        with transaction() as d:
            for who in (owner, other):
                credit(d, who, "manual:"+uid(), 12, 0)
            credit(d, owner, "reserve:"+first, 0, 4)
            credit(d, owner, "reserve:"+second, 0, 4)
            credit(d, other, "reserve:"+uid(), 0, 4)
        for who, kind, charge, held in ((other,"release",0,-4), (owner,"capture",-1,-1),
                                        (owner,"capture",-2,-4), (owner,"reserve",0,4)):
            with self.assertRaises(HTTPException), transaction() as d:
                credit(d, who, kind+":"+first, charge, held)
        with transaction() as d:
            credit(d, owner, "release:"+first, 0, -4)
        with self.assertRaises(HTTPException), transaction() as d:
            credit(d, owner, "capture:"+first, -4, -4)
        with transaction() as d:
            credit(d, owner, "capture:"+second, -4, -4)
        me = self.a.get("/api/me").json()
        self.assertEqual((me["balance"], me["reserved"]), (8,0))

    def test_concurrent_hold_finalization(self):
        from concurrent.futures import ThreadPoolExecutor
        from db import uid
        from main import credit, HTTPException
        owner = self.a.get("/api/me").json()["id"]
        key = uid()
        with transaction() as d:
            credit(d, owner, "manual:"+uid(), 10, 0)
            credit(d, owner, "reserve:"+key, 0, 4)
            credit(d, owner, "reserve:"+uid(), 0, 4)

        def finalize(kind):
            try:
                with transaction() as d:
                    credit(d, owner, kind+":"+key, -4 if kind == "capture" else 0, -4)
                return 1
            except HTTPException:
                return 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(finalize, ["capture","release"])), 1)
        self.assertEqual(self.a.get("/api/me").json()["reserved"], 4)

    def test_read_only_billing_report(self):
        from db import uid
        from main import credit
        route = "/api/admin/billing"
        self.assertEqual(self.a.get(route).status_code, 403)
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as d:
            d.run("UPDATE users SET role='admin'")
        self.assertEqual(self.a.get(route).json()["count"], 0)
        with transaction() as d:
            credit(d, owner, "manual:"+uid(), 10, 0)
            credit(d, owner, "reserve:"+uid(), 0, 3)
            d.run("UPDATE wallets SET balance=9")
            d.run("INSERT INTO provider_budgets(month,spent) VALUES('2026-01',20)")
        for _ in range(2):
            issues = self.a.get(route).json()["rows"]
            self.assertEqual({r["kind"] for r in issues}, {"wallet","orphan","provider"})
            self.assertEqual(self.a.get("/api/me").json()["balance"], 9)
        with transaction() as d:
            d.run("INSERT INTO wallet_transactions VALUES(:i,:o,:e,-1,-1,0)",
                  i=uid(),o=owner,e="capture:"+uid())
        self.assertIn("settlement", [x["kind"] for x in self.a.get(route).json()["rows"]])

    def test_failed_render_releases_once(self):
        from worker import claim, finish
        self.enqueue()
        for _ in range(3):
            job = claim()
            finish(job, None)
        finish(job, None)
        me = self.a.get("/api/me").json()
        self.assertEqual((me["balance"], me["reserved"]), (10,0))
        data = self.a.get("/api/studio").json()
        self.assertTrue(data["jobs"][0]["released"])
        self.assertEqual(sum(t["event"].startswith("release:") for t in data["wallet_transactions"]), 1)

    def test_missing_hold_blocks_render(self):
        from worker import claim
        from billing import report
        from db import uid, now
        owner = self.a.get("/api/me").json()["id"]
        project = self.a.post("/api/projects", json={"name":"No hold"}).json()["id"]
        # Simulate a legacy job with no reservation. Ledger history stays immutable.
        with transaction() as d:
            prompt = uid()
            d.run("INSERT INTO prompts VALUES(:i,:o,:p,NULL,'test',:n)",
                  i=prompt, o=owner, p=project, n=now())
            d.run("""INSERT INTO jobs(id,owner,prompt,key_id,payload,created)
                     VALUES(:i,:o,:p,:k,:body,:n)""",
                  i=uid(),o=owner,p=prompt,k=uid(),body="{}",n=now())
        self.assertIsNone(claim())
        with transaction() as d:
            self.assertEqual({x["kind"] for x in report(d)["rows"]}, {"blocked"})
        self.assertFalse(self.a.get("/api/studio").json()["jobs"][0]["released"])

    def test_legacy_approval_cannot_repeat_manual_credit(self):
        from db import uid, now
        from main import store_asset
        admin = self.account("cashier")
        owner = self.a.get("/api/me").json()["id"]
        with transaction() as d:
            d.run("UPDATE users SET role='admin' WHERE email='cashier@example.org'")
        data = dict(reference="Kpay-123", amount_mmk=5000, delta=10, confirmed=True)
        self.assertTrue(admin.post("/api/admin/manual/"+owner, json=data).is_success)
        key = uid()
        with transaction() as d:
            proof = store_asset(d, owner, "image", b"receipt")
            d.run("""INSERT INTO payments(id,owner,reference,proof,credits,created)
                     VALUES(:i,:o,' kPaY-123 ',:p,10,:n)""", i=key,o=owner,p=proof,n=now())
        self.assertEqual(admin.post("/api/admin/payment/"+key+"?approve=true").status_code, 409)
        self.assertEqual(self.a.get("/api/me").json()["balance"],10)
