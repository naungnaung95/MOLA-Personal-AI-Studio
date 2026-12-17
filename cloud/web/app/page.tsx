"use client"
import {registrationError} from "./registration"
import {moveScene,sceneCaptions} from "./story"
import {useEffect,useId,useState,FormEvent} from "react"

type User = {id:string,email:string,role:string,balance:number,reserved:number}
type Item = {id:string,name:string,kind:string,status:string,created:number,
  amount_mmk:number,proof_created:number,reference:string,body:string,role:string,suspended:number,email:string,
  action:string,actor:string,target:string,event:string,delta:number,held:number,result:string,month:string,
  spent:number,reserved:number,bible:string,estimate:number,external_id:string,request_id:string,cents:number}
type Lists = Record<string,Item[]>

async function api(path:string, data?:object, initial=false, method?:"GET"|"POST"|"DELETE") {
  const requestMethod=method || (data?"POST":"GET")
  const body = requestMethod==="DELETE" ? undefined :
    data instanceof FormData ? data : data ? JSON.stringify(data) : undefined
  const write=requestMethod!=="GET"
  const res = await fetch("/api/"+path,{method:requestMethod,body,
    headers:{"X-Mola":"1",...(write ? {"X-Mola-Preview":window.location.origin} : {}),...(data instanceof FormData?{}:{"Content-Type":"application/json"})}}).catch(()=>{throw Error("Connection failed ("+path.split("/")[0]+"). Reopen the preview.")})
  if (initial && path==="me" && res.status===401) return null
  if (!res.ok && ["register","login","me","studio","admin"].includes(path))
    throw Error(await registrationError(res,path))
  if (!res.ok) {
    if (path.startsWith("assets/") && res.status===409)
      throw Error("This media is still used by a payment or an active export.")
    throw Error(({401:"Please sign in again.",409:"Check your credits or duplicate submission.",
      422:"Check your fields and image format.",413:"Storage or file limit exceeded."} as Record<number,string>)[res.status] || "Request failed. Try again.")
  }
  return res.json().catch(()=>{throw Error("Unexpected response ("+path.split("/")[0]+"). Reopen the preview.")})
}

function PasswordField({label,creating=false,busy}:{
  label:string,creating?:boolean,busy:boolean
}){
  const id=useId()
  const [visible,setVisible]=useState(false)
  useEffect(()=>{if(busy)setVisible(false)},[busy])
  const action=visible?"Hide password":"Show password"
  return <div className="password-field">
    <label htmlFor={id}>{label}</label>
    <div className="password-control">
      <input id={id} type={visible?"text":"password"} name="password" required minLength={12}
        autoComplete={creating?"new-password":"current-password"} autoCapitalize="none"
        autoCorrect="off" spellCheck={false}/>
      <button type="button" className="password-toggle" aria-controls={id}
        aria-label={action} title={action} disabled={busy}
        onMouseDown={e=>e.preventDefault()} onClick={()=>setVisible(v=>!v)}>
        <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/>
          <circle cx="12" cy="12" r="3"/>
          {visible&&<path d="M3 3l18 18"/>}
        </svg>
      </button>
    </div>
  </div>
}

export default function Home(){
  const [user,setUser]=useState<User>()
  const [lists,setLists]=useState<Lists>({})
  const [search,setSearch]=useState("")
  const [page,setPage]=useState("Studio")
  const [register,setRegister]=useState(false)
  const [reset,setReset]=useState(false)
  const [recovery,setRecovery]=useState("")
  const [note,setNote]=useState("")
  const [busy,setBusy]=useState(false)
  const [scenes,setScenes]=useState<{id:string,seconds:number,caption:string}[]>([])
  const [portrait,setPortrait]=useState("")
  const [key,setKey]=useState("")
  const [ready,setReady]=useState(false)
  const rows=(table:string)=>lists[table]||[]
  const images=rows("assets").filter(a=>a.kind==="image")
  const tracks=rows("assets").filter(a=>a.kind==="audio").map(a=>
    <option key={a.id} value={a.id}>WAV {a.id.slice(0,8)}</option>)
  const options=images.map(a=><option key={a.id} value={a.id}>Image {a.id.slice(0,8)}</option>)
  async function refresh(initial=false){
    const me:User|null=await api("me",undefined,initial)
    if(!me)return
    const studio=await api("studio")
    if(me.role==="admin"){
      const admin=await api("admin")
      Object.assign(studio,{manualLog:admin.manual,admin:admin.payments,users:admin.users,queue:admin.jobs,
        audit:admin.audit,budgets:admin.budgets,unsettled:admin.unsettled,usage:admin.usage})
    }
    setLists(studio)
    setUser(me)
  }
  useEffect(()=>{
    setKey(crypto.randomUUID())
    refresh(true).catch(e=>setNote(e.message)).finally(()=>setReady(true))
  },[])
  useEffect(()=>{
    if(!user)return
    let live=true
    const timer=setInterval(async()=>{
      try {
        const [me,studio]=await Promise.all([api("me"),api("studio")])
        if(live){setUser(me);setLists(prev=>({...prev,...studio}))}
      } catch(e){if(live)setNote(String(e))}
    },6000)
    return ()=>{live=false;clearInterval(timer)}
  },[user?.email])
  async function act(path:string,data:object={},form?:HTMLFormElement){
    if(busy)return
    setBusy(true)
    setNote("Saving…")
    try {
      const result=await api(path,data)
      if(result.recovery){
        form?.reset()
        setRecovery(result.recovery)
        setRegister(false)
        setReset(false)
        setNote("")
        return
      }
      if(path==="logout"){location.reload();return}
      if(path==="jobs"){setKey(crypto.randomUUID());setScenes([])}
      form?.reset()
      if(path==="characters")setPortrait("")
      await refresh()
      setNote(path==="jobs"?"Render queued.":"Saved")
    } catch(e){setNote(String(e))}
    finally{setBusy(false)}
  }
  async function removeAsset(id:string,kind:"image"|"video"){
    if(busy)return
    const label=kind==="image"?"photo":"video"
    if(!confirm("Permanently delete this "+label+"? This cannot be undone."))return
    setBusy(true)
    setNote("Deleting…")
    try{
      await api("assets/"+id,undefined,false,"DELETE")
      setLists(prev=>({...prev,assets:(prev.assets||[]).filter(a=>a.id!==id)}))
      setScenes(prev=>prev.filter(scene=>scene.id!==id))
      setPortrait(prev=>prev===id?"":prev)
      setNote(label[0].toUpperCase()+label.slice(1)+" deleted.")
    }catch(e){setNote(e instanceof Error?e.message:"Delete failed. Try again.")}
    finally{setBusy(false)}
  }
  function submit(path:string){
    return (e:FormEvent<HTMLFormElement>)=>{
      e.preventDefault()
      const form=e.currentTarget, fd=new FormData(form)
      const data=Object.fromEntries([...fd.entries()].filter(([,v])=>v!==""))
      if(typeof data.email==="string")data.email=data.email.trim()
      if(path==="jobs"){
        let captions:string[]
        try {captions=sceneCaptions(scenes.map(s=>s.caption).join("\n"),scenes.length)}
        catch(error){setNote(String(error));return}
        if(!confirm("Reserve 1 demo credit for this export?"))return
        return void act(path,{...data,key,seconds:4,durations:scenes.map(s=>s.seconds),images:scenes.map(s=>s.id),captions},form)
      }
      void act(path,path==="assets"?fd:data,form)
    }
  }
  const status=<p role="status">{note}</p>
  if(!ready)return <main>Opening MOLA…</main>
  if(recovery)return <main className="welcome"><h2>Save your new recovery code</h2>
    <p>Store this code privately in your password manager. It works once and replaces any earlier code. You cannot view it again.</p>
    <article><code>{recovery}</code></article>
    <button onClick={()=>setRecovery("")}>{user?"Saved · Return to settings":"Saved · Sign in"}</button></main>
  if(!user)return <main className="welcome"><strong>◒ MOLA / 02</strong>
    <h1>Turn stills into<br/>a short film.</h1><p>Storyboard preview · 720p MP4 · No paid AI calls</p>
    <form key={reset?"reset":register?"register":"login"} onSubmit={submit(reset?"reset":register?"register":"login")}>
      <h2>{reset?"Reset password":register?"Create your account":"Welcome back"}</h2>
      <label>Email<input type="email" name="email" autoComplete="username" required/></label>
      {reset&&<label>Single-use recovery code<input name="code" type="password" required autoComplete="off"/></label>}
      <PasswordField label={reset?"New password · 12+ characters":"Password · 12+ characters"}
        creating={register||reset} busy={busy}/>
      <button disabled={busy}>{reset?"Reset password":register?"Create account":"Sign in"}</button>
      {!reset&&<button type="button" className="light" onClick={()=>setRegister(!register)}>{register?"Use existing account":"Register"}</button>}
      {!register&&<button type="button" className="light" onClick={()=>setReset(!reset)}>{reset?"Back to login":"Forgot password?"}</button>}
    </form>{status}</main>
  const pages=["Studio","Characters","Library","Wallet","History","Settings",...(user.role==="admin"?["Review","Admin"]:[])]
  return <div className="md:flex min-h-screen"><aside><strong>◒ MOLA / 02</strong>
    <nav>{pages.map(p=><button key={p} aria-current={page===p} onClick={()=>{setPage(p);setNote("");if(p==="Admin"||p==="Review")void refresh().catch(e=>setNote(String(e)))}}>{p}</button>)}</nav>
    <button className="light" onClick={()=>act("logout")}>Sign out</button></aside>
    <main><header>{user.email} · {user.balance-user.reserved} available · {user.reserved} held</header>
    <h1>{page}</h1>{status}
    <p>Photos and videos expire 30 days after upload or export, including portraits and proof images. Download a copy before expiry. Audio is kept.</p>
    <fieldset disabled={busy}>
    {page==="Studio"&&<>
      <p>1. Create a project. 2. Upload stills in Library. 3. Add and arrange your scenes.</p>
      <form onSubmit={submit("projects")}><label>Project name<input name="name" required/></label><button>Create project</button></form>
      <form onSubmit={submit("jobs")}><h2>Storyboard export</h2>
        <label>Project<select aria-label="Project" name="project" required>{rows("projects").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Character notes<select name="character"><option value="">None</option>{rows("characters").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Frame ratio<select name="frame_ratio" defaultValue="16:9">
          <option value="16:9">16:9 · Landscape (1280 × 720)</option>
          <option value="9:16">9:16 · Portrait (720 × 1280)</option>
        </select></label>
        <label>Scene notes<textarea name="prompt" required/></label>
        <label>Add image · {scenes.length}/18</label>
        <div className="image-picker" role="group" aria-label="Choose scene images from Library">
          {!images.length&&<p>Upload an image in Library first.</p>}
          {images.map(a=>{
            const added=scenes.filter(s=>s.id===a.id).length
            return <button type="button" key={a.id}
              className={"image-choice"+(added?" is-selected":"")}
              aria-pressed={added>0} disabled={scenes.length>=18}
              onClick={()=>setScenes([...scenes,{id:a.id,seconds:4,caption:""}])}>
              <img src={"/api/assets/"+a.id+"/preview"} alt={"Preview of image "+a.id.slice(0,8)} loading="lazy"/>
              <span>Image {a.id.slice(0,8)}</span>
              <small>{added?("Added "+added+" time"+(added===1?"":"s")):"Click to add scene"}</small>
            </button>
          })}
        </div>
        {scenes.map(({id,seconds,caption},i)=><div key={i} className="scene-row">
          <img src={"/api/assets/"+id+"/preview"} alt={"Scene "+(i+1)+" image preview"} loading="lazy"/>
          <div className="scene-fields">
            <b>Scene {i+1} · Image {id.slice(0,8)}</b>
            <label>Seconds<select value={seconds} onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,seconds:Number(e.target.value)}:s))}>
              {Array.from({length:10},(_,n)=><option key={n}>{n+1}</option>)}
            </select></label>
            <label>Caption<input value={caption} maxLength={80} onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,caption:e.target.value}:s))}/></label>
            <button type="button" disabled={!i} onClick={()=>setScenes(moveScene(scenes,i,-1))}>Earlier</button>
            <button type="button" disabled={i===scenes.length-1} onClick={()=>setScenes(moveScene(scenes,i,1))}>Later</button>
            <button type="button" className="light" onClick={()=>setScenes(scenes.filter((_,j)=>i!==j))}>Remove</button>
          </div>
        </div>)}
        <p>Total duration · {scenes.reduce((sum,s)=>sum+s.seconds,0)} seconds</p>
        <label>Voice-over<select name="voice"><option value="">None</option>{tracks}</select></label>
        <label>Music<select name="music"><option value="">None</option>{tracks}</select></label>
        <p>Notes are saved for reference. Motion uses zoom and fades. Audio starts at zero and ends with the film.</p>
        <button disabled={!scenes.length||!rows("projects").length||user.balance<=user.reserved}>Export 720p · 1 credit</button>
      </form></>}
    {page==="Library"&&<><form onSubmit={submit("assets")}><label>JPEG or PNG up to 5 MB, or 16-bit PCM WAV up to 3 minutes and 36 MB<input type="file" accept="image/jpeg,image/png,audio/wav,.wav" name="file" required/></label><button>Upload</button></form>
      <p className="library-hint">Images appear as thumbnails. Exported MP4 videos can be played here without downloading.</p>
      <div className="library-grid">{rows("assets").map(a=>a.kind==="image"?
        <article key={a.id} className="library-image-card">
          <a className="library-preview" href={"/api/assets/"+a.id+"/preview"} target="_blank" rel="noopener noreferrer">
            <img src={"/api/assets/"+a.id+"/preview"} alt={"Uploaded image "+a.id.slice(0,8)} loading="lazy"/>
          </a>
          <div><b>Image {a.id.slice(0,8)}</b>
            <p>Expires {new Date((a.created+2592000)*1000).toLocaleString()}</p>
            <a href={"/api/assets/"+a.id}>Download image</a>
            <button type="button" className="delete-asset" disabled={busy}
              onClick={()=>void removeAsset(a.id,"image")}>Delete photo</button>
          </div>
        </article>:a.kind==="video"?
        <article key={a.id} className="library-video-card">
          <video controls playsInline preload="metadata"
            src={"/api/assets/"+a.id+"/preview"}
            aria-label={"Play video "+a.id.slice(0,8)}>
            Your browser does not support video playback.
          </video>
          <div className="library-video-info"><b>Video {a.id.slice(0,8)}</b>
            <p>Expires {new Date((a.created+2592000)*1000).toLocaleString()}</p>
            <a href={"/api/assets/"+a.id}>Download video</a>
            <button type="button" className="delete-asset" disabled={busy}
              onClick={()=>void removeAsset(a.id,"video")}>Delete video</button>
          </div>
        </article>:
        <article key={a.id}><a href={"/api/assets/"+a.id}>Download audio {a.id.slice(0,8)}</a></article>)}</div></>}
    {page==="Characters"&&<><form onSubmit={submit("characters")}><label>Name<input name="name" required/></label>
      <label>Appearance, clothing, voice and personality<textarea name="bible" required/></label>
      <label>Portrait<select name="portrait" value={portrait} onChange={e=>setPortrait(e.target.value)}><option value="">No image</option>{options}</select></label>
      {portrait&&<div className="portrait-preview"><img src={"/api/assets/"+portrait+"/preview"} alt="Selected character portrait" loading="lazy"/><span>Selected portrait</span></div>}
      <button>Save character</button></form>
      {rows("characters").map(a=><article key={a.id}><b>{a.name}</b> · {a.bible}</article>)}</>}
    {page==="Wallet"&&<><article>
      <h2>Buy credits</h2>
      <p>Contact the administrator for pricing and manual verification. Pilot only. Do not send real money.</p>
      <p>Your MOLA ID · <code>{user.id}</code></p>
      <a className="telegram" href="https://t.me/MOLA_Suppor_t" target="_blank" rel="noopener noreferrer">Contact @MOLA_Suppor_t on Telegram</a>
      <p>Share your MOLA ID in the chat. Never share a password or recovery code. No receipt upload is required.</p>
    </article>
      {rows("manual").map(a=><article key={a.id}>{new Date(a.created*1000).toLocaleString()} · {a.reference} · {a.amount_mmk} MMK · {a.delta} credits</article>)}
      {rows("payments").map(a=><article key={a.id}>{a.reference} · {a.status}</article>)}
      {rows("wallet_transactions").map(a=><article key={a.id}>{a.event.split(":")[0]} · change {a.delta} · held change {a.held}</article>)}</>}
    {page==="Review"&&<>{!rows("admin").length&&"No pending reviews."}{rows("admin").map(a=><article key={a.id}>
      {Date.now()>=(a.proof_created+2592000)*1000 ? <span>{a.reference} · Proof expired</span> :
        <a href={"/api/admin/proof/"+a.id}>{a.reference} · Download proof</a>}
      {[true,false].map(ok=><button key={String(ok)} onClick={()=>confirm("Confirm decision?")&&act("admin/payment/"+a.id+"?approve="+ok)}>{ok?"Approve":"Reject"}</button>)}</article>)}
      <button onClick={()=>refresh().catch(e=>setNote(String(e)))}>Refresh</button></>}
    {page==="Settings"&&<form onSubmit={submit("recovery")}>
      <h2>Replace recovery code</h2><p>Creating a new code invalidates the old one immediately.</p>
      <PasswordField label="Current password" busy={busy}/>
      <button>Generate new code</button>
    </form>}
    {page==="Admin"&&user.role==="admin"&&<>
      <button onClick={()=>refresh().catch(e=>setNote(String(e)))}>Refresh dashboard</button>
      <h2>Manual transactions</h2>
      <p>Verify the transaction yourself. Use fictional payments during testing.</p>
      <label>Find a customer by email or MOLA ID<input value={search} onChange={e=>setSearch(e.target.value)}/></label>
      {search.trim()&&rows("users").filter(u=>u.role==="customer"&&!u.suspended&&
        [u.email,u.id].some(v=>v.toLowerCase().includes(search.trim().toLowerCase()))).map(u=>
        <form key={u.id} onSubmit={e=>{
          e.preventDefault()
          const form=e.currentTarget, fields=new FormData(form)
          const delta=Number(fields.get("delta")), amount_mmk=Number(fields.get("amount_mmk"))
          const reference=String(fields.get("reference")).trim()
          if(!delta){setNote("Enter a nonzero credit change.");return}
          if(confirm("Record "+reference+" for "+u.email+" · "+amount_mmk+" MMK · "+delta+" credits?"))
            void act("admin/manual/"+u.id,{delta,amount_mmk,reference,confirmed:true},form)
        }}>
          <b>{u.email}</b><p>{u.id}</p>
          <label>Unique transaction reference<input name="reference" minLength={4} maxLength={64} required/></label>
          <label>Amount in MMK (0 for a correction)<input name="amount_mmk" type="number" min={0} max={1000000000000} required/></label>
          <label>Credits to add or deduct (use minus to deduct)<input name="delta" type="number" min={-100000} max={100000} required/></label>
          <button>Record verified transaction</button>
        </form>)}
      <h2>Recent transactions</h2>
      {rows("manualLog").map(r=><article key={r.id}>{new Date(r.created*1000).toLocaleString()} · {r.email} · {r.reference} · {r.amount_mmk} MMK · {r.delta} credits</article>)}
      <h2>Accounts</h2>
      {rows("users").map(u=><article key={u.id}>{u.email} · {u.role}
        {u.role==="customer"&&<button onClick={()=>{
          if(confirm((u.suspended?"Restore ":"Suspend ")+u.email+"?"))
            void act("admin/suspend/"+u.id+"?block="+!u.suspended)
        }}>{u.suspended?"Restore":"Suspend"}</button>}
      </article>)}
      <h2>fal budget · adapter offline</h2>
      {!rows("budgets").length&&<p>No recorded requests.</p>}
      {rows("budgets").map(b=><article key={b.month}>{b.month} · spent ${(b.spent/100).toFixed(2)} · held ${(b.reserved/100).toFixed(2)} · {
        b.spent+b.reserved>=2000?"Blocked":b.spent+b.reserved>=1800?"Hold":b.spent+b.reserved>=1500?"Warning":b.spent+b.reserved>=1000?"Review":"Within budget"}</article>)}
      <h2>Invoice review</h2>
      {!rows("unsettled").length&&<p>No outstanding reservations.</p>}
      {rows("unsettled").map(r=><form key={r.id} onSubmit={e=>{
        e.preventDefault()
        const cents=Number(new FormData(e.currentTarget).get("cents"))
        if(confirm("Verified the final invoice for "+r.id+" at "+cents+" cents? This permanently closes the hold."))
          void act("admin/reconcile/"+r.id,{cents,confirmed:true})
      }}>
        <p>{r.month} · {r.status} · {r.estimate} cents held</p>
        <p>Request {r.id} · Provider ID {r.external_id||"unknown"}</p>
        <label>Confirmed cost in US cents<input name="cents" type="number" min={0} max={1000000} step={1} required/></label>
        <button>Record final amount</button>
      </form>)}
      {rows("usage").map(r=><article key={r.id}>{r.request_id} · {r.cents} cents settled</article>)}
      <h2>Recent jobs</h2>
      {!rows("queue").length&&<p>No jobs.</p>}
      {rows("queue").map(j=><article key={j.id}>{j.id.slice(0,8)} · {j.status}</article>)}
      <h2>Audit trail</h2>
      {!rows("audit").length&&<p>No events.</p>}
      {rows("audit").map(a=><article key={a.id}>{new Date(a.created*1000).toLocaleString()} · {a.action} · {a.actor.slice(0,8)} → {a.target.slice(0,8)}</article>)}
    </>}
    {page==="History"&&<>{!rows("jobs").length&&"No exports yet."}{rows("jobs").map(j=><article key={j.id}>{j.status} · {new Date(j.created*1000).toLocaleString()} {j.result&&<a href={"/api/assets/"+j.result}>Download MP4</a>}</article>)}
      {rows("prompts").map(a=><article key={a.id}>{a.body}</article>)}</>}
    </fieldset></main></div>
}
