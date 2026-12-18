"""Persisted Wan worker with isolated provider queues. Never resubmits an ambiguous createTask."""
import json,logging,os,time
import kie,providers,storage,wavespeed
from db import now,transaction
from main import credit,event,store_asset

TRIAL="efc5cb03-dfc1-492e-84b1-a54c762e802b"

def transition(db,k,s,p,delay=0):
    db.run("UPDATE jobs SET status=:s,progress=:p,lease=:l WHERE id=:i",s=s,p=p,l=now()+delay,i=k); event(db,k,s)
def finish(db,row,data=None,provider_failed=False):
    k,o=row["id"],row["owner"]; price=json.loads(row["payload"])["credits"]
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
def start(row, wave=False):
    prefix = "wave" if wave else "kie"
    queued, sending, waiting = (prefix + suffix for suffix in ("_queued","_sending","_waiting"))
    provider = wavespeed if wave else kie
    k=row["id"]
    try:
        spec,task=prepare(row, wave)
        if wave:
            cents = wavespeed.CENTS
            if wavespeed.balance() < cents / 100:
                raise ValueError("Insufficient WaveSpeed balance")
        else:
            units,_=spec.cost()
            cents=(units+1)//2
            if kie.balance()<units: raise ValueError("Insufficient Kie balance")
    except Exception as e:
        logging.warning("Wan preflight failed (%s)",type(e).__name__)
        with transaction() as d:
            r=d.one("SELECT * FROM jobs WHERE id=:i AND status=:status"+d.lock,i=k,status=queued)
            if r: finish(d,r)
        return
    with transaction() as d:
        user=d.one("SELECT * FROM users WHERE id=:o"+d.lock,o=row["owner"])
        r=d.one("SELECT * FROM jobs WHERE id=:i AND status=:status"+d.lock,i=k,status=queued)
        if not r:return
        if user["role"]!="admin" or user["suspended"]: finish(d,r); return
        try: providers.reserve_in(d,k,cents)
        except ValueError: finish(d,r); return
        transition(d,k,sending,10,180)
    try:
        if k == TRIAL:
            storage.client().put_object(Bucket=storage.remote(),Key="mola-trials/wan-40-v1",Body=b"claimed",IfNoneMatch="*")
        tid=provider.submit(task)
    except Exception as e:
        logging.warning("Wan submission uncertain (%s); not resubmitting",type(e).__name__)
        return
    with transaction() as d:
        d.run("UPDATE provider_requests SET external_id=:e,status='submitted' WHERE id=:i AND status='uncertain'",i=k,e=tid)
        r=d.one("SELECT * FROM jobs WHERE id=:i"+d.lock,i=k)
        if r and r["status"]==sending: transition(d,k,waiting,30,10)
def tick(trial=False, *, wave=False):
    if trial and wave:
        raise ValueError("The trial is KIE only")
    if not trial and os.getenv("WAVESPEED_ENABLED" if wave else "KIE_ENABLED")!="1":return False
    queued, waiting = ("wave_queued","wave_waiting") if wave else ("kie_queued","kie_waiting")
    with transaction() as d:
        scope = "id=:trial" if trial else "id<>:trial"
        r=d.one(f"""SELECT * FROM jobs WHERE {scope} AND status IN (:queued,:waiting) AND lease<=:n
                   ORDER BY lease,created LIMIT 1"""+(" FOR UPDATE SKIP LOCKED" if d.lock else ""),trial=TRIAL,n=now(),queued=queued,waiting=waiting)
        if not r:return False
        if now()-r["created"]>3600:
            finish(d,r); return True
        d.run("UPDATE jobs SET lease=:l WHERE id=:i",l=now()+120,i=r["id"])
        inv=d.one("SELECT external_id FROM provider_requests WHERE id=:i",i=r["id"]) if r["status"]==waiting else None
    if r["status"]==queued:start(r, wave);return True
    try:
        data=(wavespeed if wave else kie).poll(inv["external_id"])
        if data is not None and data is not False:
            if wave:
                wavespeed.validate(data)
            else:
                p=json.loads(r["payload"]); p.pop("images",None);p.pop("credits",None)
                kie.validate(data,kie.WanRequest.model_validate(p))
        with transaction() as d:
            cur=d.one("SELECT * FROM jobs WHERE id=:i AND status=:status"+d.lock,i=r["id"],status=waiting)
            if cur:
                if data is None:d.run("UPDATE jobs SET lease=:l WHERE id=:i",l=now()+10,i=r["id"])
                else:finish(d,cur,data,provider_failed=data is False and not wave)
    except Exception as e:logging.warning("Kie poll retry (%s)",type(e).__name__)
    return True
if __name__=="__main__":
    wave = os.getenv("WAN_PROVIDER") == "wavespeed"
    prefix = "WAVESPEED" if wave else "KIE"
    if os.getenv(prefix+"_ENABLED")!="1" or not os.getenv(prefix+"_API_KEY") or not storage.remote():
        raise SystemExit("Wan disabled or missing provider/R2 configuration")
    while True:
        try:
            if not tick(wave=wave):time.sleep(3)
        except Exception as e:logging.error("Wan worker (%s)",type(e).__name__);time.sleep(15)
