"""Kie Wan 2.6 adapter. API credentials stay server-side."""
import os, json, re, subprocess, tempfile
from typing import Literal
from uuid import UUID
import httpx
from pydantic import BaseModel, ConfigDict, Field

BASE="https://api.kie.ai/api/v1"
ALLOWED={"tempfile.aiquickdraw.com","file.aiquickdraw.com","static.aiquickdraw.com","tempfile.redpandaai.co"}
class WanRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    key: UUID
    project: UUID
    image: UUID|None=None
    prompt: str=Field(min_length=2,max_length=1500)
    seconds: Literal[5,10,15]=5
    resolution: Literal["720p","1080p"]="720p"
    audio: bool=True
    def cost(self):
        u=self.seconds//5; hi=self.resolution=="1080p"
        if self.image:
            provider=(60 if hi else 40)//(1 if self.audio else 2)
            mola=(6 if hi else 4)//(1 if self.audio else 2)
        else:
            if not self.audio: raise ValueError("Text-to-video requires native audio")
            provider,mola=(105,11) if hi else (70,7)
        return provider*u,mola*u
    def task(self,url=None):
        fields={"prompt":self.prompt,"duration":str(self.seconds),"resolution":self.resolution,
                "multi_shots":False,"nsfw_checker":True}
        model="wan/2-6-text-to-video"
        if self.image:
            if not url: raise ValueError("Missing signed source image")
            fields.update(image_urls=[url],audio=self.audio)
            model="wan/2-6-flash-image-to-video"
        return {"model":model,"input":fields}
def request(path,**kw):
    key=os.environ.get("KIE_API_KEY","").strip()
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        raise ValueError("Invalid Kie API key configuration")
    with httpx.Client(timeout=30,trust_env=False,follow_redirects=False) as c:
        r=c.request("POST" if "json" in kw else "GET",BASE+path,headers={"Authorization":"Bearer "+key},**kw)
        r.raise_for_status(); body=r.json()
    if body.get("code")!=200: raise RuntimeError("Kie API rejected the request")
    return body["data"]
def balance():
    n=request("/chat/credit")
    if type(n) not in (int,float) or n<0: raise ValueError("Invalid Kie balance response")
    return n
def submit(task):
    data=request("/jobs/createTask",json=task); tid=data.get("taskId","")
    if not isinstance(tid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}",tid): raise ValueError("Invalid Kie task ID")
    return tid
def poll(task_id):
    d=request("/jobs/recordInfo",params={"taskId":task_id})
    if d.get("taskId")!=task_id: raise ValueError("Kie task mismatch")
    if d.get("state")=="fail": return False
    if d.get("state")!="success": return None
    result=json.loads(d["resultJson"])
    return download(result["resultUrls"][0])
def download(raw):
    u=httpx.URL(raw)
    if u.scheme!="https" or u.host not in ALLOWED or u.userinfo or u.port: raise ValueError("Unexpected Kie media host")
    b=bytearray()
    with httpx.stream("GET",u,timeout=45,follow_redirects=False,trust_env=False,headers={"Accept-Encoding":"identity"}) as r:
        r.raise_for_status()
        for chunk in r.iter_raw():
            if len(b)+len(chunk)>100_000_000: raise ValueError("Video exceeds size limit")
            b.extend(chunk)
    return bytes(b)
def probe_mp4(data):
    if data[4:8]!=b"ftyp": raise ValueError("Expected MP4")
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        f.write(data); f.flush()
        meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-protocol_whitelist","file","-f","mov","-show_streams","-show_format","-of","json",f.name],stderr=subprocess.DEVNULL,timeout=20))
    return meta

def validate(data,spec):
    meta=probe_mp4(data)
    v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    a=[s for s in meta["streams"] if s["codec_type"]=="audio"]
    if min(v["width"],v["height"])!=int(spec.resolution[:-1]) or abs(float(meta["format"]["duration"])-spec.seconds)>.75 or bool(a)!=spec.audio:
        raise ValueError("Unexpected video resolution, duration or audio")
