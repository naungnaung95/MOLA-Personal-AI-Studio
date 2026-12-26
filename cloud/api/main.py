import billing
import provider_panel as panel
import storage
import wan_errors
import retention
from kie import WanRequest
from wavespeed import WaveRequest
from fastapi import Form, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from uuid import UUID
from typing import Literal
import hashlib
import json
import os
import secrets
import re
from collections import defaultdict, deque
from threading import Lock, BoundedSemaphore

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ConfigDict
from db import now, uid, transaction

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
attempts = defaultdict(deque)
mutex = Lock()


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail":"Check the submitted fields"}, 422)


def write_rejection(headers):
    expected = os.environ["ORIGIN"]
    if headers.getlist("x-mola") != ["1"]:
        return "client"
    origins = headers.getlist("origin")
    if origins == [expected]:
        return None
    preview = re.fullmatch(r"https://([a-z0-9-]+-8080\.app\.github\.dev)", expected)
    if not preview:
        return "origin"
    if origins not in (["http://localhost:8080"], ["https://localhost:8080"]):
        return "origin"
    if headers.getlist("sec-fetch-site") != ["same-origin"]:
        return "context"
    # A forwarded preview may also replace Host. In that case require
    # the exact external origin supplied by the same-origin web client.
    hosts = headers.getlist("host")
    if hosts == [preview.group(1)]:
        return None
    if hosts != ["localhost:8080"]:
        return "host"
    if headers.getlist("x-mola-preview") != [expected]:
        return "preview"
    return None


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method != "GET":
        reason = write_rejection(req.headers)
        if reason:
            return JSONResponse({"detail":"Origin rejected", "reason":reason}, 403,
                                headers={"Cache-Control": "no-store"})
        ip = req.client.host
        with mutex:
            bucket = attempts[ip]
            while bucket and bucket[0] <= now()-60:
                bucket.popleft()
            if len(bucket) >= 40:
                return JSONResponse({"detail":"Try later"}, 429)
            bucket.append(now())
    response = await call_next(req)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def require(ok, status=409):
    if not ok:
        raise HTTPException(status, "Request denied")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def database():
    with transaction() as db:
        yield db


DB = Depends(database, scope="function")


def current(req: Request, db=DB):
    user = db.one("""SELECT u.id,u.email,u.role,u.created FROM users u JOIN sessions s ON s.owner=u.id
        WHERE s.token=:t AND s.expires>:n AND u.suspended=0""" + db.lock,
        t=digest(req.cookies.get("__Host-mola","")), n=now())
    require(user, 401)
    return user


USER = Depends(current, scope="function")


def admin(user=USER):
    require(user["role"]=="admin", 403)
    return user


ADMIN = Depends(admin, scope="function")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class PaymentSimulation(Input):
    method: Literal["kbzpay", "usdt"]
    credits: Literal[50, 100, 250, 500, 1000]
    scenario: Literal["confirmed", "pending", "underpaid", "duplicate", "failed"]


@app.post("/api/admin/simulate-payment")
def simulate_payment(data: PaymentSimulation, user=ADMIN):
    """One isolated rehearsal per request. Never accept provider events here."""
    # Fictional package prices in whole kyats or whole test USDT.
    currency, pack_price = ("MMK", 25000) if data.method == "kbzpay" else ("USDT", 5)
    due = (data.credits // 50) * pack_price
    received = due - 1 if data.scenario == "underpaid" else due
    state = data.scenario if data.scenario in ("pending", "failed") else "confirmed"
    if state == "confirmed" and received != due:
        state = "review"

    # Duplicate delivery of the same fictional event within this simulation.
    events = ["test-transaction"] * (2 if data.scenario == "duplicate" else 1)
    ledger = {}
    for event in events:
        if state == "confirmed":
            ledger.setdefault(event, data.credits)
    return {"simulation": True, "currency": currency, "due": due, "status": state,
            "deliveries": len(events), "simulated_credits": sum(ledger.values())}


class Login(Input):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=12, max_length=128)


@app.get("/api/health")
def health(db=DB):
    db.run("SELECT id FROM users LIMIT 1")
    return {"ok": True}


# Limit concurrent 64 MiB Argon2 operations on the pilot host.
hash_slots = BoundedSemaphore(2)


def password_hash(password):
    with hash_slots:
        return derive_hash(password)


def derive_hash(password):
    return Argon2id(salt=secrets.token_bytes(16), length=32, iterations=3,
                    lanes=2, memory_cost=65536).derive_phc_encoded(password.encode())


def check_password(row, password):
    require(row, 401)
    try:
        with hash_slots:
            Argon2id.verify_phc_encoded(password.encode(), row["password"])
    except InvalidKey:
        raise HTTPException(401, "Request denied") from None


class Reset(Login):
    code: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")


class Confirm(Input):
    password: str = Field(min_length=12, max_length=128)


@app.post("/api/register")
def register(data: Login):
    owner = uid()
    code = secrets.token_urlsafe(32)
    encoded = password_hash(data.password)
    with transaction() as db:
        require(db.run("""INSERT INTO users(id,email,password,created,recovery_hash)
            VALUES(:i,:e,:p,:n,:h) ON CONFLICT(email) DO NOTHING""",
            i=owner,e=data.email.lower(),p=encoded,n=now(),h=digest(code)).rowcount)
        db.run("INSERT INTO wallets(owner) VALUES(:o)",o=owner)
    return {"recovery": code}


@app.post("/api/reset")
def reset(data: Reset, db=DB):
    row = db.one("SELECT id,recovery_hash FROM users WHERE email=:e AND suspended=0"+db.lock,
                 e=data.email.lower())
    actual = (row or {}).get("recovery_hash") or "0"*64
    require(secrets.compare_digest(actual, digest(data.code)), 401)
    replacement = secrets.token_urlsafe(32)
    db.run("UPDATE users SET password=:p,recovery_hash=:h WHERE id=:i",
           i=row["id"],p=password_hash(data.password),h=digest(replacement))
    db.run("DELETE FROM sessions WHERE owner=:o",o=row["id"])
    audit(db,row,"password reset",row["id"])
    return {"recovery": replacement}


@app.post("/api/recovery")
def rotate(data: Confirm, user=USER, db=DB):
    row = db.one("SELECT password FROM users WHERE id=:i",i=user["id"])
    check_password(row,data.password)
    code = secrets.token_urlsafe(32)
    db.run("UPDATE users SET recovery_hash=:h WHERE id=:i",h=digest(code),i=user["id"])
    audit(db,user,"rotate recovery code",user["id"])
    return {"recovery":code}


@app.post("/api/login")
def login(data: Login, response: Response):
    with transaction() as db:
        row = db.one("SELECT id,password FROM users WHERE email=:e AND suspended=0",
                     e=data.email.lower())
    check_password(row, data.password)
    token = secrets.token_urlsafe(32)
    with transaction() as db:
        # A reset or suspension during verification invalidates the earlier read.
        require(db.one("SELECT id FROM users WHERE id=:i AND password=:p AND suspended=0"+db.lock,
                       i=row["id"], p=row["password"]), 401)
        db.run("INSERT INTO sessions VALUES(:i,:o,:t,:x)",i=uid(),o=row["id"],t=digest(token),x=now()+43200)
    response.set_cookie("__Host-mola",token,max_age=43200,httponly=True,secure=True,samesite="strict")
    return {"ok": True}


@app.post("/api/logout")
def logout(req: Request, response: Response, user=USER, db=DB):
    db.run("DELETE FROM sessions WHERE token=:t",t=digest(req.cookies["__Host-mola"]))
    response.delete_cookie("__Host-mola",secure=True,httponly=True)
    return {"ok": True}


def wan_access(user):
    return user["role"] == "admin" or (
        user["role"] == "customer" and os.getenv("MOLA_CUSTOMER_WAN") == "1")


def wave_enabled(user):
    return (wan_access(user) and os.getenv("WAVESPEED_ENABLED") == "1"
            and os.getenv("WAVESPEED_CONFIGURED") == "1" and bool(storage.remote()))


def admin_free(user):
    return user["role"] == "admin" and os.getenv("MOLA_ADMIN_FREE") == "1"


def ai_enabled(user):
    return (user["role"] == "admin" and os.getenv("MOLA_AI_VIDEO") == "1"
            and os.getenv("FAL_CONFIGURED") == "1")


@app.get("/api/me")
def me(user=USER,db=DB):
    access = user["role"] == "admin" or panel.allowed(db, "customers")
    return {**user, "wavespeed_enabled": access and wave_enabled(user) and panel.allowed(db, "wave"),
            "admin_free":admin_free(user), "ai_video":ai_enabled(user),
            "kie_enabled": access and wan_access(user) and os.getenv("KIE_ENABLED")=="1"
            and bool(storage.remote()) and panel.allowed(db, "kie"),
            **db.one("SELECT balance,reserved FROM wallets WHERE owner=:o",o=user["id"])}


def owned(db, table, key, owner):
    # Table names are internal constants.
    lock = db.lock if table == "assets" else ""
    item = db.one(f"SELECT * FROM {table} WHERE id=:i AND owner=:o" + lock,
                  i=str(key),o=owner)
    require(item,404)
    if table == "projects":
        require(not db.one("""SELECT id FROM audit_logs WHERE actor=:o
                AND action='delete session' AND target=:i""", o=owner, i=str(key)), 404)
    if table == "assets":
        require(item["kind"] not in ("kbzpay","wavepay"), 404)
        require(retention.remaining(item) != 0, 410)
    return item


def audit(db,user,action,target):
    db.run("INSERT INTO audit_logs VALUES(:i,:o,:a,:t,:n)",
           i=uid(),o=user["id"],a=action,t=str(target),n=now())


@app.get("/api/studio")
def studio(user=USER,db=DB):
    result = {table:db.rows(f"SELECT * FROM {table} WHERE owner=:o ORDER BY created DESC LIMIT 100",
                            o=user["id"]) for table in
              ("characters","prompts","jobs","wallet_transactions")}
    result["payments"] = db.rows("""SELECT p.*,a.kind AS method FROM payments p
        JOIN assets a ON a.id=p.proof WHERE p.owner=:o ORDER BY p.created DESC,p.id LIMIT 100""", o=user["id"])
    result["projects"] = db.rows("""SELECT * FROM projects p WHERE owner=:o AND NOT EXISTS
        (SELECT 1 FROM audit_logs a WHERE a.actor=p.owner AND a.target=p.id AND a.action='delete session')
        ORDER BY created DESC, id LIMIT 100""", o=user["id"])
    # Show a release only when a ledger entry exists, including older jobs
    # whose reserve may be outside the last hundred wallet events.
    released = {r["id"] for r in db.rows("""SELECT j.id FROM jobs j JOIN wallet_transactions t
        ON t.owner=j.owner AND t.event='release:' || CAST(j.id AS TEXT)
        WHERE j.owner=:o AND j.status='failed' ORDER BY j.created DESC LIMIT 100""", o=user["id"])}
    for job in result["jobs"]:
        if job["status"] == "failed":
            job["released"] = job["id"] in released
    result["wallet_transactions"].sort(
        key=lambda tx: (tx["created"], not tx["event"].startswith("reserve:")), reverse=True)
    if user["role"] == "admin":
        errors = db.rows("""SELECT e.job,e.status,r.status AS invoice FROM job_events e
            JOIN jobs j ON j.id=e.job LEFT JOIN provider_requests r ON r.id=j.id
            WHERE j.owner=:o AND j.status='failed' AND e.status LIKE 'wan_error:%'
            ORDER BY e.created DESC LIMIT 100""", o=user["id"])
        details = {row["job"]:row for row in errors}
        for job in result["jobs"]:
            detail = details.get(job["id"])
            if detail:
                job["failure"] = wan_errors.message(detail["status"].removeprefix(wan_errors.PREFIX))
                job["review"] = detail["invoice"] in ("uncertain", "submitted")
    cutoff = now() - retention.LIFETIME
    result["assets"] = db.rows(f"""SELECT * FROM assets WHERE owner=:o AND size>0 AND kind NOT IN ('kbzpay','wavepay')
        AND NOT ({retention.DUE}) ORDER BY created DESC LIMIT 100""", o=user["id"], cutoff=cutoff)
    expired = {a["id"] for a in db.rows(
        f"SELECT id FROM assets WHERE owner=:o AND ({retention.DUE} OR size=0)",
        o=user["id"], cutoff=cutoff)}
    for table, field in (("jobs", "result"), ("characters", "portrait"), ("payments", "proof")):
        for item in result[table]:
            if item[field] in expired:
                item[field] = None
    result["manual"] = db.rows("""SELECT id,reference,amount_mmk,delta,created
        FROM manual_transactions WHERE owner=:o ORDER BY created DESC LIMIT 100""", o=user["id"])
    return result


class Name(Input):
    name: str = Field(min_length=1,max_length=100,pattern=r"\S")


@app.post("/api/projects")
def project(data: Name,user=USER,db=DB):
    key = uid()
    db.run("INSERT INTO projects VALUES(:i,:o,:s,:n)",i=key,o=user["id"],s=data.name,n=now())
    return {"id":key}


@app.delete("/api/projects/{key}")
def delete_session(key: UUID, user=USER, db=DB):
    # Keep prompt history, credits and invoices intact for completed sessions.
    owner = user["id"]
    owned(db, "projects", key, owner)
    require(not db.one("""SELECT j.id FROM jobs j JOIN prompts p ON p.id=j.prompt
        LEFT JOIN provider_requests r ON r.id=j.id
        WHERE j.owner=:o AND p.project=:i AND
        (j.status NOT IN ('complete','failed') OR r.status IN ('uncertain','submitted'))""",
        o=owner, i=str(key)), 409)
    audit(db, user, "delete session", key)
    return {"ok": True}


@app.get("/api/admin/profiles")
def creator_profiles(offset: int = 0, q: str = "", user=ADMIN, db=DB):
    require(offset >= 0 and len(q) <= 120, 422)
    rows = db.rows("""SELECT id,email,role,created,suspended FROM users
        WHERE lower(email) LIKE :q OR lower(CAST(id AS TEXT)) LIKE :q ORDER BY created DESC,id LIMIT 21 OFFSET :offset""",
        q="%" + q.lower() + "%", offset=offset)
    return {"rows": rows[:20], "more": len(rows) > 20}


@app.get("/api/admin/profiles/{owner}")
def creator_results(owner: UUID, offset: int = 0, user=ADMIN, db=DB):
    require(offset >= 0, 422)
    require(db.one("SELECT id FROM users WHERE id=:o", o=str(owner)), 404)
    rows = db.rows("""SELECT id,created FROM assets a WHERE owner=:o AND kind='video'
        AND size>0 AND created>:cutoff AND NOT EXISTS (SELECT 1 FROM payments WHERE proof=a.id)
        ORDER BY created DESC,id LIMIT 13 OFFSET :offset""", o=str(owner),
        cutoff=now()-retention.LIFETIME, offset=offset)
    return {"rows": rows[:12], "more": len(rows) > 12}


@app.get("/api/admin/profiles/{owner}/videos/{key}")
def creator_video(owner: UUID, key: UUID, user=ADMIN, db=DB):
    item = owned(db, "assets", key, str(owner))
    require(item["kind"] == "video" and not db.one(
        "SELECT id FROM payments WHERE proof=:i", i=str(key)), 404)
    return download(item, inline=True)


class Character(Name):
    bible: str = Field(min_length=1,max_length=4000)
    portrait: UUID | None = None


@app.post("/api/characters")
def character(data: Character,user=USER,db=DB):
    key = uid()
    portrait = str(data.portrait) if data.portrait else None
    if portrait:
        require(owned(db,"assets",portrait,user["id"])["kind"]=="image",422)
    db.run("INSERT INTO characters VALUES(:i,:o,:s,:b,:p,:n)",
           i=key,o=user["id"],s=data.name,b=data.bible,p=portrait,n=now())
    return {"id":key}


def store_asset(db,owner,kind,data):
    total = db.one("SELECT COALESCE(SUM(size),0) AS used FROM assets WHERE owner=:o",o=owner)
    require(total["used"]+len(data)<=500_000_000,413)
    key = uid()
    db.run("INSERT INTO assets VALUES(:i,:o,:k,:s,:n)",i=key,o=owner,k=kind,s=len(data),n=now())
    storage.put(key,data)
    return key


@app.post("/api/assets")
def upload(file: UploadFile,user=USER,db=DB):
    if file.content_type in {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}:
        audio = file.file.read(36_000_001)
        require(len(audio) <= 36_000_000, 413)
        try:
            wav = storage.wav_bytes(audio)
        except ValueError:
            raise HTTPException(422, "Use a 16-bit PCM WAV up to three minutes") from None
        return {"id": store_asset(db, user["id"], "audio", wav)}
    data = file.file.read(5_000_001)
    require(len(data)<=5_000_000,413)
    try:
        clean = storage.image_bytes(data,file.content_type)
    except ValueError:
        raise HTTPException(422,"Invalid image") from None
    return {"id":store_asset(db,user["id"],"image",clean)}


def download(item, inline=False):
    ttl = retention.remaining(item)
    require(ttl != 0, 410)
    key = item["id"]
    media_type = {"video":"video/mp4", "image":"image/jpeg"}.get(item["kind"])
    if storage.remote():
        return RedirectResponse(storage.signed(
            key, min(90, ttl or 90), inline=inline,
            content_type=media_type if inline else None))
    if inline:
        require(media_type is not None, 404)
        return FileResponse(storage.path(key), media_type=media_type)
    return FileResponse(storage.path(key),filename=key+{"video":".mp4","audio":".wav","image":".jpg","kbzpay":".jpg","wavepay":".jpg"}[item["kind"]])


@app.get("/api/assets/{key}")
def asset(key: UUID,user=USER,db=DB):
    return download(owned(db,"assets",key,user["id"]))


@app.get("/api/assets/{key}/preview")
def asset_preview(key: UUID,user=USER,db=DB):
    item = owned(db,"assets",key,user["id"])
    require(item["kind"] in ("image", "video"), 404)
    return download(item, inline=True)


@app.delete("/api/assets/{key}")
def delete_asset(key: UUID,user=USER,db=DB):
    item = owned(db,"assets",key,user["id"])
    require(item["kind"] in ("image", "video"), 404)
    # Keep payment evidence immutable, even after a payment is settled.
    proof = db.one("SELECT id FROM payments WHERE owner=:o AND proof=:i",
                   o=user["id"],i=str(key))
    require(not proof, 409)
    # A queued or running export still needs its source images.
    if item["kind"] == "image":
        for job in db.rows("SELECT payload FROM jobs WHERE owner=:o AND status IN ('queued','running','kie_queued','kie_sending','kie_waiting','wave_queued','wave_sending','wave_waiting')",
                           o=user["id"]):
            try:
                images = json.loads(job["payload"]).get("images", [])
            except (TypeError, ValueError):
                require(False, 409)
            require(str(key) not in [str(image) for image in images], 409)
    storage.delete(str(key))
    db.run("UPDATE assets SET size=0 WHERE id=:i AND owner=:o",i=str(key),o=user["id"])
    audit(db,user,"delete asset",key)
    return {"ok":True}


def credit(db,owner,event,delta,held):
    # Serializing on the wallet makes capture/release mutually exclusive even
    # when two worker attempts are finishing different jobs for the same owner.
    wallet = db.one("SELECT balance,reserved FROM wallets WHERE owner=:o"+db.lock, o=owner)
    require(wallet and type(delta) is int and type(held) is int)
    kind, _, key = event.partition(":")
    if kind in ("capture", "release"):
        require(key and billing.open_hold(db, owner, key, -held))
        require(delta == (held if kind == "capture" else 0))
    elif kind == "reserve":
        require(key and delta == 0 and held > 0)
    else:
        require(held >= 0)
    balance = wallet["balance"] + delta
    reserved = wallet["reserved"] + held
    require(0 <= reserved <= balance <= 2_147_483_647)
    require(db.run("""INSERT INTO wallet_transactions VALUES(:i,:o,:e,:d,:h,:n)
            ON CONFLICT(event) DO NOTHING""", i=uid(),o=owner,e=event,d=delta,h=held,n=now()).rowcount == 1)
    db.run("UPDATE wallets SET balance=:b,reserved=:r WHERE owner=:o",
           b=balance, r=reserved, o=owner)


@app.get("/api/admin/billing")
def billing_report(user=ADMIN, db=DB):
    return billing.report(db)


def wan_limit(db, owner):
    entry = db.one("""SELECT action,created FROM audit_logs
        WHERE target=:o AND action LIKE 'wan daily limit %'
        ORDER BY created DESC,id DESC LIMIT 1""", o=owner)
    if not entry:
        return None, 0
    value = entry["action"].split()[-1]
    return (None if value == "off" else int(value)), entry["created"]


def wan_today(db, owner, timestamp):
    start = timestamp - timestamp % 86400
    return db.one("""SELECT COUNT(*) AS total FROM jobs j
        WHERE j.owner=:o AND j.created>=:start AND j.created<:end
        AND EXISTS (SELECT 1 FROM job_events e WHERE e.job=j.id
            AND e.status IN ('kie_queued','wave_queued'))""",
        o=owner, start=start, end=start+86400)["total"]


class DailyLimit(Input):
    limit: int | None = Field(..., strict=True, ge=0, le=100000)


@app.post("/api/admin/customers/{customer}/limit")
def set_daily_limit(customer: UUID, data: DailyLimit, user=ADMIN, db=DB):
    owner = str(customer)
    require(db.one("SELECT id FROM users WHERE id=:o AND role='customer'" + db.lock, o=owner), 404)
    previous, stamp = wan_limit(db, owner)
    if previous != data.limit:
        value = "off" if data.limit is None else str(data.limit)
        # Serialize same-second edits under the customer row lock.
        db.run("INSERT INTO audit_logs VALUES(:i,:a,:v,:o,:n)", i=uid(), a=user["id"],
               v="wan daily limit "+value, o=owner, n=max(now(), stamp+1))
    return {"limit": data.limit}


@app.get("/api/admin/customers/{customer}")
def customer_detail(customer: UUID, offset: int = 0, user=ADMIN, db=DB):
    require(offset >= 0, 422)
    owner = str(customer)
    account = db.one("""SELECT u.email,u.suspended,w.balance,w.reserved
        FROM users u JOIN wallets w ON w.owner=u.id
        WHERE u.id=:o AND u.role='customer'""", o=owner)
    require(account, 404)
    costs = db.one("""SELECT COALESCE(SUM(u.cents),0) AS cents
        FROM jobs j JOIN provider_usage u ON u.request_id=j.id WHERE j.owner=:o""", o=owner)
    rows = db.rows("""SELECT j.id,j.created,j.status,j.payload,u.cents
        FROM jobs j LEFT JOIN provider_usage u ON u.request_id=j.id
        WHERE j.owner=:o ORDER BY j.created DESC,j.id DESC LIMIT 11 OFFSET :skip""",
        o=owner, skip=offset)
    for row in rows:
        spec = json.loads(row.pop("payload"))
        row["source"] = ("WaveSpeed" if spec.get("model") == "wan22" else
                         "KIE" if "credits" in spec else "Studio")
    return {**account, **costs, "limit": wan_limit(db, owner)[0],
            "today": wan_today(db, owner, now()), "jobs": rows[:10], "more": len(rows)>10}


# Use the same normalized reference for both channels and manual adjustments.
def lock_reference(db):
    if db.lock:
        db.run("SELECT pg_advisory_xact_lock(412005)")


@app.post("/api/topups")
def submit_topup(file: UploadFile, method: Literal["kbzpay", "wavepay"] = Form(...),
                 credits: str = Form(...), reference: str = Form(...), user=USER, db=DB):
    require(user["role"] == "customer", 403)
    require(credits in {"50", "100", "250", "500", "1000"}, 422)
    ref = reference.strip()
    require(re.fullmatch(r"[a-zA-Z0-9-]{4,64}", ref), 422)
    ref = ref.upper()
    raw = file.file.read(5_000_001)
    require(len(raw) <= 5_000_000, 413)
    try:
        clean = storage.image_bytes(raw, file.content_type)
    except ValueError:
        raise HTTPException(422, "Invalid receipt") from None
    owner = user["id"]
    require(db.one("""SELECT COUNT(*) AS n FROM payments
        WHERE owner=:o AND status='pending'""", o=owner)["n"] < 5, 409)
    lock_reference(db)
    for table in ("payments", "manual_transactions"):
        require(not db.one(f"SELECT id FROM {table} WHERE UPPER(TRIM(reference))=:r", r=ref))
    proof_id = store_asset(db, owner, method, clean)
    key = uid()
    db.run("""INSERT INTO payments(id,owner,reference,proof,credits,created)
        VALUES(:i,:o,:r,:p,:c,:n)""", i=key, o=owner, r=ref, p=proof_id, c=int(credits), n=now())
    audit(db, user, "submit "+method+" receipt", key)
    return {"id": key, "status": "pending"}


class ReceiptCheck(Input):
    reference: str = Field(max_length=64)
    amount_mmk: int = Field(strict=True, gt=0)
    verified: bool = Field(strict=True)


class ManualEntry(Input):
    reference: str = Field(min_length=4, max_length=64, pattern="^[a-zA-Z0-9-]+$")
    amount_mmk: int = Field(strict=True, ge=0, le=10**12)
    delta: int = Field(strict=True, ge=-100000, le=100000)
    confirmed: bool = Field(strict=True)


@app.post("/api/admin/manual/{customer}")
def record_manual(customer: UUID, data: ManualEntry, user=ADMIN, db=DB):
    require(data.confirmed and data.delta != 0, 422)
    owner = str(customer)
    require(db.one("SELECT id FROM users WHERE id=:o AND role='customer' AND suspended=0"
                   + db.lock, o=owner), 404)
    lock_reference(db)
    ref = data.reference.upper()
    require(not db.one("SELECT id FROM payments WHERE UPPER(TRIM(reference))=:r", r=ref))
    key = uid()
    require(db.run("""INSERT INTO manual_transactions
        (id,owner,actor,reference,amount_mmk,delta,created)
        VALUES(:i,:o,:a,:r,:m,:d,:t) ON CONFLICT(reference) DO NOTHING""",
        i=key, o=owner, a=user["id"], r=ref, m=data.amount_mmk, d=data.delta, t=now()).rowcount)
    credit(db, owner, "manual:" + key, data.delta, 0)
    audit(db, user, "manual credit adjustment", key)
    return {"id": key}


@app.get("/api/admin")
def overview(user=ADMIN,db=DB):
    return {"users":db.rows("SELECT id,email,role,suspended FROM users ORDER BY created DESC LIMIT 100"),
            "payments":db.rows("""SELECT p.*, a.created AS proof_created,a.kind AS method,u.email FROM payments p
                JOIN assets a ON a.id=p.proof JOIN users u ON u.id=p.owner
                WHERE p.status='pending' ORDER BY p.created,p.id LIMIT 100"""),
            "manual":db.rows("""SELECT m.*,u.email FROM manual_transactions m
                JOIN users u ON u.id=m.owner ORDER BY m.created DESC LIMIT 100"""),
            "jobs":db.rows("SELECT id,status,attempts FROM jobs ORDER BY created DESC LIMIT 100"),
            "unsettled":db.rows("SELECT r.*, j.status AS job_status FROM provider_requests r LEFT JOIN jobs j ON j.id=r.id WHERE r.status != 'closed' ORDER BY r.month,r.id LIMIT 100"),
            "usage":db.rows("SELECT * FROM provider_usage ORDER BY created DESC LIMIT 100"),
            "budgets":db.rows("SELECT * FROM provider_budgets ORDER BY month DESC LIMIT 12"),
            "audit":db.rows("SELECT * FROM audit_logs ORDER BY created DESC LIMIT 100")}


class Invoice(Input):
    cents: int = Field(strict=True, ge=0, le=1_000_000)
    confirmed: bool = Field(strict=True)


@app.post("/api/admin/reconcile/{key}")
def reconcile_invoice(key: UUID, data: Invoice, user=ADMIN, db=DB):
    from providers import settle
    require(data.confirmed, 422)
    job = db.one("SELECT status FROM jobs WHERE id=:i"+db.lock, i=str(key))
    if job and job["status"] in {"kie_recover","wave_recover","kie_sending","kie_waiting","wave_sending","wave_waiting"}:
        raise HTTPException(409, "Wait for the active task to finish before settling")
    try:
        settle(db, str(key), data.cents)
    except ValueError:
        raise HTTPException(409, "Missing or already reconciled request") from None
    audit(db, user, "provider invoice settled", key)
    return {"ok": True}


@app.get("/api/admin/proof/{key}")
def proof(key: UUID,user=ADMIN,db=DB):
    row = db.one("SELECT a.* FROM assets a JOIN payments p ON p.proof=a.id WHERE p.id=:i",i=str(key))
    require(row,404)
    audit(db,user,"read proof",key)
    return download(row)


@app.post("/api/admin/payment/{key}")
def review(key: UUID,approve: bool,check: ReceiptCheck | None = None,user=ADMIN,db=DB):
    row = db.one("SELECT * FROM payments WHERE id=:i AND status='pending'"+db.lock,i=str(key))
    require(row and row["owner"]!=user["id"])
    if approve:
        receipt = db.one("SELECT * FROM assets WHERE id=:p AND owner=:o",
                         p=row["proof"], o=row["owner"])
        require(receipt and retention.remaining(receipt) != 0, 410)
        reference = row["reference"].strip().upper()
        if receipt["kind"] in ("kbzpay","wavepay"):
            require(check and check.verified and check.reference.strip().upper() == reference
                    and check.amount_mmk == row["credits"] * 500, 422)
            require(db.one("SELECT id FROM users WHERE id=:o AND role='customer' AND suspended=0"
                           + db.lock, o=row["owner"]))
        lock_reference(db)
        require(reference and not db.one("SELECT id FROM manual_transactions WHERE UPPER(TRIM(reference))=:r",
                                         r=reference))
        require(not db.one("""SELECT id FROM payments WHERE status='approved'
                AND UPPER(TRIM(reference))=:r""", r=reference))
    status = "approved" if approve else "rejected"
    db.run("UPDATE payments SET status=:s WHERE id=:i",s=status,i=str(key))
    if approve:
        credit(db,row["owner"],"approved:"+str(key),row["credits"],0)
    audit(db,user,status,key)
    return {"status":status}


@app.post("/api/admin/suspend/{key}")
def suspend(key: UUID,block: bool,user=ADMIN,db=DB):
    require(db.run("UPDATE users SET suspended=:b WHERE id=:i AND role='customer'",
                   b=int(block),i=str(key)).rowcount)
    if block:
        db.run("DELETE FROM sessions WHERE owner=:i",i=str(key))
    audit(db,user,"suspend" if block else "restore",key)
    return {"ok":True}


class Story(Input):
    ai_consent: bool = Field(default=False, strict=True)
    voice: UUID | None = None
    music: UUID | None = None
    captions: list[str] = Field(default_factory=list, max_length=18)
    project: UUID
    character: UUID | None = None
    prompt: str = Field(min_length=1,max_length=3000)
    images: list[UUID] = Field(min_length=1,max_length=18)
    seconds: int = Field(ge=1,le=10)
    durations: list[int] | None = Field(default=None, max_length=18)
    frame_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16)$")
    key: UUID


def event(db,key,status):
    db.run("INSERT INTO job_events VALUES(:i,:j,:s,:n)",i=uid(),j=key,s=status,n=now())


@app.post("/api/jobs")
def queue(data: Story,user=USER,db=DB):
    owner = user["id"]
    if data.durations is not None:
        require(len(data.durations) == len(data.images)
                and all(1 <= n <= 10 for n in data.durations), 422)
    exclude = {"durations"} if data.durations is None else set()
    if data.ai_consent:
        require(ai_enabled(user), 403)
        require(len(data.images) == 1 and data.seconds == 5 and data.durations in (None, [5])
                and 0 < len(data.prompt.strip()) and len(data.prompt) <= 1500, 422)
    else:
        exclude.add("ai_consent")
    payload = data.model_dump_json(exclude=exclude)
    previous = db.one("SELECT id,payload FROM jobs WHERE owner=:o AND key_id=:k",o=owner,k=str(data.key))
    if previous:
        original = json.loads(previous["payload"])
        original.pop("admin_free", None)
        require(original == json.loads(payload))
        return {"id":previous["id"]}
    owned(db,"projects",data.project,owner)
    if data.character:
        owned(db,"characters",data.character,owner)
    require(len(data.captions) <= len(data.images), 422)
    for line in data.captions:
        require(len(line) <= 80 and (not line or line.isprintable())
                and not set(line).intersection("{}" + chr(92)), 422)
    for track in (data.voice, data.music):
        if track:
            require(owned(db, "assets", track, owner)["kind"] == "audio", 422)
    for image in data.images:
        require(owned(db,"assets",image,owner)["kind"]=="image")
    key,prompt = uid(),uid()
    if admin_free(user):
        payload = json.dumps({**json.loads(payload), "admin_free": True})
        audit(db, user, "admin wallet waived", key)
    else:
        credit(db,owner,"reserve:"+key,0,1)
    db.run("INSERT INTO prompts VALUES(:i,:o,:p,:c,:b,:n)",i=prompt,o=owner,p=str(data.project),
           c=str(data.character) if data.character else None,b=data.prompt,n=now())
    db.run("""INSERT INTO jobs(id,owner,prompt,key_id,payload,created)
              VALUES(:i,:o,:p,:k,:v,:n)""",i=key,o=owner,p=prompt,k=str(data.key),v=payload,n=now())
    if data.ai_consent:
        audit(db,user,"fal image-to-video consent",key)
    event(db,key,"queued")
    return {"id":key}



def enqueue_wan(db, user, key, encoded, data, submitted_at=None):
    status = "wave_queued" if isinstance(data, WaveRequest) else "kie_queued"
    prompt=uid()
    db.run("INSERT INTO prompts VALUES(:i,:o,:p,NULL,:b,:n)",
           i=prompt,o=user["id"],p=str(data.project),b=data.prompt,n=now())
    db.run("""INSERT INTO jobs(id,owner,prompt,key_id,payload,status,created)
              VALUES(:i,:o,:p,:k,:v,:status,:n)""",
           i=key,o=user["id"],p=prompt,k=str(data.key),v=encoded,status=status,n=submitted_at if submitted_at is not None else now())
    event(db,key,status)

@app.post("/api/wan")
def customer_wan(data: WanRequest | WaveRequest, user=USER, db=DB):
    require(user["role"] == "customer" and wan_access(user), 403)
    return generate_wan(data, user, db)


@app.post("/api/admin/wan")
def generate_wan(data: WanRequest | WaveRequest, user=ADMIN, db=DB):
    wave = isinstance(data, WaveRequest)
    if wave:
        require(wave_enabled(user), 503)
    else:
        require(os.getenv("KIE_ENABLED") == "1" and storage.remote(), 503)
    owner=user["id"]
    if not wave and not data.image and not data.audio:
        raise HTTPException(422, "Text-to-video requires audio")
    payload=data.model_dump(mode="json")
    payload["images"]=[payload["image"]] if data.image else []
    mola = 0 if admin_free(user) else (1 if wave else data.cost()[1])
    payload["credits"]=mola
    encoded=json.dumps(payload,sort_keys=True)
    previous=db.one("SELECT id,payload FROM jobs WHERE owner=:o AND key_id=:k",o=owner,k=str(data.key))
    if previous:
        original = json.loads(previous["payload"])
        require("credits" in original and {**original, "credits": mola} == payload)
        return {"id":previous["id"]}
    require(panel.allowed(db, "wave" if wave else "kie"), 503)
    require(user["role"] == "admin" or panel.allowed(db, "customers"), 503)
    # current() locks this owner. A new client key must not bypass a pending invoice.
    for pending in db.rows("""SELECT j.payload FROM jobs j
            LEFT JOIN provider_requests r ON r.id=j.id
            WHERE j.owner=:o AND (j.status IN ('kie_recover','wave_recover','kie_queued','kie_sending','kie_waiting',
                'wave_queued','wave_sending','wave_waiting') OR
                (j.status='failed' AND r.status IN ('uncertain','submitted')))""", o=owner):
        old = json.loads(pending["payload"])
        fields = ("model","prompt","image","resolution","seconds","audio")
        if "credits" in old and all(old.get(f)==payload.get(f) for f in fields):
            raise HTTPException(409, "Check the existing job and provider invoice first")
    owned(db,"projects",data.project,owner)
    if data.image:
        image=owned(db,"assets",data.image,owner)
        require(image["kind"]=="image" and 0<image["size"]<=10_000_000,422)
        require(not db.one("SELECT id FROM payments WHERE proof=:i",i=str(data.image)),403)
    submitted_at = now()
    if user["role"] == "customer":
        limit, _ = wan_limit(db, owner)
        if limit is not None and wan_today(db, owner, submitted_at) >= limit:
            raise HTTPException(429, "Daily Wan limit reached")
    key=uid()
    if mola:
        credit(db,owner,"reserve:"+key,0,mola)
    else:
        audit(db, user, "admin wallet waived", key)
    enqueue_wan(db, user, key, encoded, data, submitted_at)
    audit(db,user,"WaveSpeed Wan 2.2 requested" if wave else "Wan generation requested",key)
    return {"id":key}


@app.get("/api/admin/providers")
def provider_summary(user=ADMIN, db=DB):
    return panel.snapshot(db)


@app.post("/api/admin/providers/check")
def check_balances(user=ADMIN):
    return {"requested": [key for key in panel.COST if panel.request_check(key)]}


class Switch(Input):
    paused: bool = Field(strict=True)
    version: UUID | None
    confirmed: Literal[True]


@app.post("/api/admin/providers/switch/{name}")
def switch_provider(name: Literal["kie","wave","customers"], data: Switch, user=ADMIN, db=DB):
    # Serialize operators and reject stale screens, including same-second writes.
    if db.lock:
        db.run("SELECT pg_advisory_xact_lock(312004)")
    old = panel.latest(db, name)
    require((old["id"] if old else None) == (str(data.version) if data.version else None))
    require(not old or old["created"] < now())
    require(panel.allowed(db, name) == data.paused)
    audit(db, user, "generation paused" if data.paused else "generation resumed", panel.TARGETS[name])
    return panel.snapshot(db)


@app.post("/api/admin/providers/recover/{key}")
def recover_result(key: UUID, user=ADMIN, db=DB):
    # No arbitrary task-ID attachment. Only re-read this job's already recorded provider result.
    job = db.one("SELECT * FROM jobs WHERE id=:i"+db.lock, i=str(key))
    require(job and job["status"] == "failed" and job["result"] is None)
    request = db.one("SELECT * FROM provider_requests WHERE id=:i"+db.lock, i=str(key))
    require(request and request["status"] == "submitted" and request["external_id"])
    payload = json.loads(job["payload"])
    require("credits" in payload)
    name = "wave" if payload.get("model") == "wan22" else "kie"
    require(panel.online(name), 503)
    require(db.one("SELECT id FROM job_events WHERE job=:i AND status=:s",
                   i=str(key), s=name+"_sending"))
    db.run("UPDATE jobs SET status=:s,lease=0 WHERE id=:i", s=name+"_recover", i=str(key))
    audit(db, user, "recheck existing result", key)
    return {"ok":True}


# Optional Phase 4 bridge. Only Studio owns the wallet and provider credentials.
class AgentCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent: UUID
    action: Literal["probe", "pair", "account", "history", "services", "trial", "claim"]


class PairApproval(BaseModel):
    code: str = Field(pattern=r"^[0-9a-f]{32}$")


def bridge_key():
    key = os.getenv("MOLA_BRIDGE_SECRET", "")
    require(len(key) >= 43 and key.isascii(), 503)
    return key


@app.get("/api/agent/connect")
def connect_page(user=USER):
    from fastapi.responses import HTMLResponse
    bridge_key()
    return HTMLResponse("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connect MOLA Agent</title>
<style>body{font:17px/1.6 system-ui;background:#eff7fc;color:#10263c;margin:7vh auto;
max-width:30em;padding:2em}input,button{font:inherit;padding:.7em;border-radius:.6em;
border:1px solid #abd;box-sizing:border-box;width:100%;margin:.5em 0}
button{background:#065985;color:white;cursor:pointer}</style>
<h1>Connect MOLA Agent</h1>
<p>Only enter a code from your own agent. This grants access to wallet totals,
agent transactions, service status and a one-time trial claim until logout or session expiry.
It cannot spend credits. Never approve a code sent by someone else.</p>
<form><label>Pairing code<input required pattern="[0-9a-f]{32}" autocomplete="off"></label>
<button>Allow this agent</button></form><output></output>
<script>
document.querySelector('form').onsubmit=async e=>{
 e.preventDefault();const field=document.querySelector('input'),out=document.querySelector('output');
 try{const r=await fetch('/api/agent/approve',{method:'POST',
 headers:{'Content-Type':'application/json','X-Mola':'1','X-Mola-Preview':location.origin},
 body:JSON.stringify({code:field.value})});
 out.textContent=r.ok?'Connected. Return to your agent.':'Check your session and pairing code.';
 field.value='';}catch{out.textContent='Connection unavailable.'}
}
</script></html>""", headers={"X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"})


@app.post("/api/agent/approve")
def approve_agent(data: PairApproval, req: Request, user=USER, db=DB):
    bridge_key()
    sid = db.one("SELECT id FROM sessions WHERE token=:t AND owner=:o AND expires>:n",
                 t=digest(req.cookies["__Host-mola"]), o=user["id"], n=now())
    require(sid, 401)
    result = db.run("""UPDATE mola_agent_links SET owner=:o,session_id=:s,challenge=NULL
        WHERE challenge=:c AND expires>:n AND (owner IS NULL OR owner=:o)""",
        o=user["id"], s=sid["id"], c=digest(data.code), n=now())
    require(result.rowcount == 1, 403)
    return {"ok": True}


def bridge_auth(req: Request):
    expected = "Bearer " + bridge_key()
    values = req.headers.getlist("authorization")
    require(len(values) == 1 and secrets.compare_digest(values[0].encode(), expected.encode()), 401)


@app.post("/internal/agent", dependencies=[Depends(bridge_auth)])
def agent_bridge(data: AgentCommand, db=DB):
    agent = str(data.agent)
    if data.action == "probe":
        db.run("SELECT agent FROM mola_agent_links LIMIT 0")
        return {"bridge":"ready","generation_enabled":False}
    if data.action == "pair":
        code = secrets.token_hex(16)
        db.run("""INSERT INTO mola_agent_links(agent,challenge,expires)
            VALUES(:a,:c,:x) ON CONFLICT(agent) DO UPDATE SET
            challenge=excluded.challenge,expires=excluded.expires""",
            a=agent, c=digest(code), x=now()+300)
        return {"code":code,"valid_seconds":300,
                "approval_url":os.environ["ORIGIN"]+"/api/agent/connect"}
    user = db.one("""SELECT u.id,u.role FROM mola_agent_links l
        JOIN sessions s ON s.id=l.session_id AND s.owner=l.owner
        JOIN users u ON u.id=s.owner WHERE l.agent=:a AND u.suspended=0
        AND s.expires>:n""" + db.lock, a=agent, n=now())
    require(user, 403)
    owner = user["id"]
    if data.action == "services":
        info = me(user=user, db=db)
        r2_ok = False
        if storage.remote():
            try:
                storage.client().list_objects_v2(Bucket=storage.remote(),Prefix="mola-checks/",MaxKeys=1)
                r2_ok = True
            except Exception:
                pass  # No storage credentials or object names cross the bridge.
        return {"r2_configured":bool(storage.remote()), "r2_readable":r2_ok,
                "kie_enabled":info["kie_enabled"], "kie_worker_online":panel.online("kie"),
                "wavespeed_enabled":info["wavespeed_enabled"],
                "wavespeed_worker_online":panel.online("wave"), "generation_enabled":False}
    if data.action == "history":
        return {"transactions":db.rows("""SELECT t.id,t.created,t.delta,t.held,
            'trial' AS kind FROM wallet_transactions t JOIN audit_logs a
            ON a.actor=t.owner AND a.target=:agent AND a.action='agent trial'
            WHERE t.owner=:o AND t.event=:event ORDER BY t.created DESC LIMIT 50""",
            agent=agent,o=owner,event="agent-trial:"+owner)}
    wallet = db.one("SELECT balance,reserved FROM wallets WHERE owner=:o"+db.lock,o=owner)
    require(wallet)
    if data.action == "account":
        return {"verified":True, "currency":"MOLA", **wallet,
                "available":wallet["balance"]-wallet["reserved"]}
    event = "agent-trial:"+owner
    claimed = db.one("SELECT id FROM wallet_transactions WHERE owner=:o AND event=:e",
                     o=owner,e=event)
    # Studio registration alone does not prove that two accounts are different people.
    eligible = owner in os.getenv("MOLA_TRIAL_OWNERS","").split(",")
    added = 0
    if data.action == "claim" and not claimed and eligible:
        credit(db,owner,event,2,0)
        audit(db,user,"agent trial",agent)
        added = 2
    return {"status":"claimed" if claimed or added else
            ("eligible" if eligible else "verification_required"),
            "newly_granted":added,"currency":"MOLA","spendable":False,
            "scope":"studio","balance":wallet["balance"]+added}
