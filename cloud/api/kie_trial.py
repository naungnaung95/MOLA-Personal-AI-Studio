"""One-time, explicit 40-credit Kie test using an original generated landscape."""
import json,math,random,sys,time
from io import BytesIO
from PIL import Image,ImageDraw
import kie,storage
from db import now,transaction,uid
from kie_worker import tick
from main import enqueue_wan,store_asset
TRIAL="efc5cb03-dfc1-492e-84b1-a54c762e802b"
def landscape():
 im=Image.new("RGB",(1280,720));d=ImageDraw.Draw(im);rng=random.Random(26)
 for y in range(720):
  t=y/720;c=tuple(round(a+(b-a)*t) for a,b in zip((46,57,110),(24,55,86)))
  d.line((0,y,1279,y),fill=c)
 d.ellipse((834,196,1000,362),fill="#ffe9aa")
 for i,c in enumerate(["#9b6376","#634c70","#303952"]):
  pts=[(x,int(240+i*55+50*math.sin(x/139+i)+rng.random()*7)) for x in range(0,1285,4)]
  d.polygon(pts+[(1284,420),(0,420)],fill=c)
 d.polygon([(280,548),(544,548),(493,583),(315,583)],fill="#20283f")
 d.polygon([(397,320),(397,536),(289,536)],fill="#fff3d9")
 d.polygon([(408,345),(410,536),(521,536)],fill="#fb9869")
 d.line((403,310,403,551),fill="#27263a",width=5)
 b=BytesIO();im.save(b,"JPEG",quality=94);return b.getvalue()
def create(balance):
 with transaction() as db:
  if db.one("SELECT id FROM jobs WHERE id=:i",i=TRIAL):return
  if balance<40:raise SystemExit("At least 40 Kie credits required")
  admins=db.rows("SELECT id FROM users WHERE role='admin' AND suspended=0"+db.lock)
  if len(admins)!=1 or not storage.remote():raise SystemExit("Requires exactly one active admin and R2")
  owner=admins[0]["id"];project=uid()
  db.run("INSERT INTO projects VALUES(:i,:o,'Wan audio test',:n)",i=project,o=owner,n=now())
  image=store_asset(db,owner,"image",landscape())
  spec=kie.WanRequest(key=TRIAL,project=project,image=image,prompt="A small sailboat glides slowly across a sunset lake. Gentle ripples, softly billowing sails, distant birds and audible water lapping. Keep the illustrated landscape and steady camera. No speech or music.")
  if spec.cost()[0]!=40 or not spec.audio or spec.seconds!=5 or spec.resolution!="720p":raise SystemExit("Trial cap/settings changed")
  payload=dict(spec.model_dump(mode="json"),images=[image],credits=0)
  enqueue_wan(db,{"id":owner},TRIAL,json.dumps(payload),spec)
def main():
 if sys.argv[1:]!=["--spend-40"]:raise SystemExit("Explicit --spend-40 required")
 balance=kie.balance();print("Kie credits before:",balance,flush=True);create(balance)
 previous=""
 for _ in range(180):
  tick(trial=True)
  with transaction() as db:r=db.one("SELECT status,result FROM jobs WHERE id=:i",i=TRIAL)
  if r["status"]!=previous:previous=r["status"];print(previous,flush=True)
  if previous=="complete":print("PASS: MP4 with audio saved to admin Library");print("Kie credits after:",kie.balance());return
  if previous=="failed":raise SystemExit("Trial failed; inspect Kie task history before any retry")
  time.sleep(5)
 raise SystemExit("Pending: rerun the same command to resume polling, not resubmit")
if __name__=="__main__":
 try:main()
 except Exception as e:raise SystemExit("Trial stopped ("+type(e).__name__+"); inspect Kie history") from None
