"""Persisted Wan worker with isolated provider queues. Never resubmits an ambiguous createTask."""
import json,logging,os,time
import billing
import wan_errors
import provider_panel as panel
import kie,providers,storage,wavespeed
from db import now,transaction
from main import credit,event,store_asset,wan_access

TRIAL="efc5cb03-dfc1-492e-84b1-a54c762e802b"

def transition(db,k,s,p,delay=0):
    db.run("UPDATE jobs SET status=:s,progress=:p,lease=:l WHERE id=:i",s=s,p=p,l=now()+delay,i=k); event(db,k,s)
def finish(db,row,data=None,provider_failed=False):
    k,o=row["id"],row["owner"]; price=json.loads(row["payload"])["credits"]
    if price and not billing.open_hold(db, o, k, price):
        transition(db, k, "failed", 0)
        event(db, k, "wan_error:billing")
        return
    result=store_asset(db,o,"video",data) if data else None
    if price: credit(db,o,("capture:" if result else "release:")+k,-price if result else 0,-price)
    if provider_failed:
        inv=db.one("SELECT status FROM provider_requests WHERE id=:i"+db.lock,i=k)
        if inv and inv["status"]!="closed": providers.settle(db,k,0)
    db.run("UPDATE jobs SET result=:r WHERE id=:i",r=result,i=k)
    transition(db,k,"complete" if result else "failed",100 if result else 0)
def prepare(row, wave=False):
    p=json.loads(row["payload"]); p.pop("images",None); p.pop("credits",None)
    spec=(wavespeed.WaveRequest if wave else kie.WanRequest).model_validate(p); url=None
    if spec.image:
        key=str(spec.image); content=storage.read(key)
        if len(content)>10_000_000: raise ValueError("Image too large")
        url=storage.signed(key,ttl=1800,inline=True,content_type="image/jpeg")
    return spec,spec.task(url)

def fail(db, row, reason, *, unbilled=False):
    """Caller locks a nonterminal job. Both ledger updates commit with the failure."""
    logging.warning("Wan job %s failed. %s", row["id"], wan_errors.message(reason))
    event(db, row["id"], wan_errors.PREFIX + reason)
    finish(db, row, provider_failed=unbilled)


def submission_error(key, sending, reason, *, unbilled=False):
    with transaction() as d:
        row = d.one("SELECT * FROM jobs WHERE id=:i AND status=:s"+d.lock, i=key, s=sending)
        if row:
            fail(d, row, reason, unbilled=unbilled)


def recover_stale(db, row):
    """Caller holds the expired sending job. Never repeat a potentially paid POST."""
    invoice = db.one("SELECT external_id FROM provider_requests WHERE id=:i"+db.lock, i=row["id"])
    if invoice and invoice["external_id"] and now()-row["created"] <= 3600:
        transition(db, row["id"], row["status"].replace("_sending", "_waiting"), 30)
    else:
        fail(db, row, "unknown")


def sweep_stale():
    # Also works when the provider is disabled or the CLI trial has exited.
    with transaction() as db:
        rows = db.rows("""SELECT * FROM jobs WHERE status IN ('kie_sending','wave_sending')
                          AND lease<=:n ORDER BY lease LIMIT 50""" +
                       (" FOR UPDATE SKIP LOCKED" if db.lock else ""), n=now())
        for row in rows:
            recover_stale(db, row)
        return len(rows)


def start(row, wave=False):
    prefix = "wave" if wave else "kie"
    queued, sending, waiting = (prefix + suffix for suffix in ("_queued","_sending","_waiting"))
    provider = wavespeed if wave else kie
    k = row["id"]
    stage = "source"
    try:
        spec, task = prepare(row, wave)
        stage = "preflight"
        units = wavespeed.CENTS / 100 if wave else spec.cost()[0]
        cents = wavespeed.CENTS if wave else (units+1)//2
        if provider.balance() < units:
            submission_error(k, queued, "balance")
            return
    except Exception as exc:
        submission_error(k, queued, wan_errors.reason(exc, stage))
        return
    with transaction() as d:
        user = d.one("SELECT * FROM users WHERE id=:o"+d.lock, o=row["owner"])
        r = d.one("SELECT * FROM jobs WHERE id=:i AND status=:s"+d.lock, i=k, s=queued)
        if not r:
            return
        if not panel.allowed(d, prefix) or (user["role"] == "customer" and not panel.allowed(d, "customers")):
            fail(d, r, "paused")
            return
        # A customer can never run a waived or trial request.
        price = 1 if wave else spec.cost()[1]
        amount = json.loads(r["payload"])["credits"]
        if amount and (amount != price or not billing.open_hold(d, r["owner"], k, price)):
            # An inconsistent hold needs investigation, never another debit.
            transition(d, k, "failed", 0)
            event(d, k, "wan_error:billing")
            return
        if (not wan_access(user) or user["suspended"] or
                (user["role"] != "admin" and (k == TRIAL or not amount))):
            fail(d, r, "access")
            return
        try:
            providers.reserve_in(d, k, cents)
        except ValueError:
            fail(d, r, "budget")
            return
        transition(d, k, sending, 10, 180)
    if k == TRIAL:
        try:
            storage.client().put_object(Bucket=storage.remote(), Key="mola-trials/wan-40-v1",
                                        Body=b"claimed", IfNoneMatch="*")
        except Exception:
            # A previous claim may have reached the provider. Preserve the invoice.
            submission_error(k, sending, "marker")
            return
    try:
        tid = provider.submit(task)
    except Exception as exc:
        rejected = isinstance(exc, wan_errors.ProviderError) and exc.rejected
        submission_error(k, sending, wan_errors.reason(exc, "unknown"), unbilled=rejected)
        return
    with transaction() as d:
        # Consistent lock order for the worker, stale cleanup and invoice review.
        r = d.one("SELECT status FROM jobs WHERE id=:i"+d.lock, i=k)
        d.run("""UPDATE provider_requests SET external_id=:e,
                 status=CASE WHEN status='uncertain' THEN 'submitted' ELSE status END
                 WHERE id=:i AND external_id IS NULL""", i=k, e=tid)
        if r and r["status"] == sending:
            transition(d, k, waiting, 30, 10)

def tick(trial=False, *, wave=False):
    if trial and wave:
        raise ValueError("The trial is KIE only")
    if not trial and os.getenv("WAVESPEED_ENABLED" if wave else "KIE_ENABLED")!="1":return False
    queued, waiting = ("wave_queued","wave_waiting") if wave else ("kie_queued","kie_waiting")
    sending = "wave_sending" if wave else "kie_sending"
    recovering = "wave_recover" if wave else "kie_recover"
    with transaction() as d:
        scope = "id=:trial" if trial else "id<>:trial"
        r=d.one(f"""SELECT * FROM jobs WHERE {scope} AND status IN (:queued,:waiting,:sending,:recovering) AND lease<=:n
                   ORDER BY lease,created LIMIT 1"""+(" FOR UPDATE SKIP LOCKED" if d.lock else ""),trial=TRIAL,n=now(),queued=queued,waiting=waiting,sending=sending,recovering=recovering)
        if not r:return False
        if r["status"] == sending:
            recover_stale(d, r)
            return True
        recovery = r["status"] == recovering
        if not recovery and now()-r["created"]>3600:
            fail(d, r, "timeout")
            return True
        d.run("UPDATE jobs SET lease=:l WHERE id=:i",l=now()+120,i=r["id"])
        inv=d.one("SELECT external_id FROM provider_requests WHERE id=:i",i=r["id"]) if r["status"]==waiting or recovery else None
    if r["status"]==queued:start(r, wave);return True
    try:
        data=(wavespeed if wave else kie).poll(inv["external_id"])
        if data is not None and data is not False:
            if wave:
                wavespeed.validate(data)
            else:
                p=json.loads(r["payload"]); p.pop("images",None);p.pop("credits",None)
                kie.validate(data,kie.WanRequest.model_validate(p))
        if recovery:
            complete_recheck(r, data)
            return True
        with transaction() as d:
            cur=d.one("SELECT * FROM jobs WHERE id=:i AND status=:status"+d.lock,i=r["id"],status=waiting)
            if cur:
                if data is None:d.run("UPDATE jobs SET lease=:l WHERE id=:i",l=now()+10,i=r["id"])
                elif data is False:
                    fail(d, cur, "failed", unbilled=not wave)
                else:
                    finish(d, cur, data)
    except Exception as e:
        logging.warning("Wan result unavailable (%s)",type(e).__name__)
        if recovery:
            complete_recheck(r, None)
    return True


def complete_recheck(row, data):
    # The original failure released its MOLA hold. Never capture or release it twice.
    with transaction() as d:
        current = d.one("SELECT * FROM jobs WHERE id=:i AND status=:s"+d.lock,
                        i=row["id"], s=row["status"])
        if not current:
            return
        if not data:
            transition(d, row["id"], "failed", 0)
            return
        asset = store_asset(d, row["owner"], "video", data)
        d.run("UPDATE jobs SET result=:a WHERE id=:i", a=asset, i=row["id"])
        transition(d, row["id"], "complete", 100)


if __name__=="__main__":
    wave = os.getenv("WAN_PROVIDER") == "wavespeed"
    prefix = "WAVESPEED" if wave else "KIE"
    if os.getenv(prefix+"_ENABLED")!="1" or not os.getenv(prefix+"_API_KEY") or not storage.remote():
        raise SystemExit("Wan disabled or missing provider/R2 configuration")
    thread = None
    name = "wave" if wave else "kie"
    if os.getenv("MOLA_PROVIDER_DIR"):
        panel.path(name, "json").unlink(missing_ok=True)
    while True:
        thread = panel.heartbeat(name, thread)
        try:
            if not tick(wave=wave):time.sleep(3)
        except Exception as e:logging.error("Wan worker (%s)",type(e).__name__);time.sleep(15)
