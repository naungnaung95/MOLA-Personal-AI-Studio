"use client"
import {moveScene,sceneCaptions} from "./story"
import {useEffect,useState,FormEvent} from "react"

type User = {email:string,role:string,balance:number,reserved:number}
type Item = {id:string,name:string,kind:string,status:string,created:number,
  reference:string,body:string,role:string,suspended:number,email:string,
  action:string,actor:string,target:string,event:string,delta:number,held:number,result:string,month:string,
  spent:number,reserved:number,bible:string,estimate:number,external_id:string,request_id:string,cents:number}
type Lists = Record<string,Item[]>

async function api(path:string, data?:object) {
  const body = data instanceof FormData ? data : JSON.stringify(data)
  const res = await fetch("/api/"+path,{method:data?"POST":"GET",body,
    headers:{"X-Mola":"1",...(data instanceof FormData?{}:{"Content-Type":"application/json"})}})
  if (!res.ok) throw Error(({401:"Please sign in again.",409:"Check your credits or duplicate submission.",
    422:"Check your fields and image format.",413:"Storage or file limit exceeded."} as Record<number,string>)[res.status] || "Request failed. Try again.")
  return res.json()
}

export default function Home(){
  const [user,setUser]=useState<User>()
  const [lists,setLists]=useState<Lists>({})
  const [page,setPage]=useState("Studio")
  const [register,setRegister]=useState(false)
  const [reset,setReset]=useState(false)
  const [recovery,setRecovery]=useState("")
  const [note,setNote]=useState("")
  const [busy,setBusy]=useState(false)
  const [scenes,setScenes]=useState<{id:string,seconds:number,caption:string}[]>([])
  const [aiImage,setAiImage]=useState("")
  const [aiPrompt,setAiPrompt]=useState("")
  const [aiResolution,setAiResolution]=useState<"720p"|"1080p">("720p")
  const [aiDuration,setAiDuration]=useState<5|10|15>(5)
  const aiCredits=(aiResolution==="720p"?4:6)*(aiDuration/5)

  const [key,setKey]=useState("")
  const [ready,setReady]=useState(false)
  const rows=(table:string)=>lists[table]||[]
  const images=rows("assets").filter(a=>a.kind==="image")
  const tracks=rows("assets").filter(a=>a.kind==="audio").map(a=>
    <option key={a.id} value={a.id}>WAV {a.id.slice(0,8)}</option>)
  const options=images.map(a=><option key={a.id} value={a.id}>Image {a.id.slice(0,8)}</option>)
  async function refresh(){
    const me:User=await api("me")
    const studio=await api("studio")
    if(me.role==="admin"){
      const admin=await api("admin")
      Object.assign(studio,{admin:admin.payments,users:admin.users,queue:admin.jobs,
        audit:admin.audit,budgets:admin.budgets,unsettled:admin.unsettled,usage:admin.usage})
    }
    setLists(studio)
    setUser(me)
  }
  useEffect(()=>{
    setKey(crypto.randomUUID())
    refresh().catch(e=>{if(!e.message.includes("sign in"))setNote(e.message)}).finally(()=>setReady(true))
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
      await refresh()
      setNote(path==="jobs"?"Render queued.":"Saved")
    } catch(e){setNote(String(e))}
    finally{setBusy(false)}
  }
  function submit(path:string){
    return (e:FormEvent<HTMLFormElement>)=>{
      e.preventDefault()
      const form=e.currentTarget, fd=new FormData(form)
      const data=Object.fromEntries([...fd.entries()].filter(([,v])=>v!==""))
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
      <label>Email<input type="email" name="email" required/></label>
      {reset&&<label>Single-use recovery code<input name="code" type="password" required autoComplete="off"/></label>}
      <label>{reset?"New password":"Password"} · 12+ characters<input type="password" name="password" minLength={12} required/></label>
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
    <fieldset disabled={busy}>
    {page==="Studio"&&<>
      <p>1. Create a project. 2. Upload stills in Library. 3. Add and arrange your scenes.</p>
      <form onSubmit={submit("projects")}><label>Project name<input name="name" required/></label><button>Create project</button></form>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><p className="text-xs font-semibold uppercase tracking-wider text-slate-500">AI video · Wan 2.6 I2V Flash</p>
            <h2 className="text-xl font-semibold">Image + Prompt to Video</h2>
            <p className="text-sm text-slate-500">Animate one image with your prompt and automatically generated audio.</p></div>
          <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">Provider integration pending</span>
        </div>
        <label>Source image
          <select value={aiImage} onChange={e=>setAiImage(e.target.value)}>
            <option value="">Choose an image from Library</option>{options}
          </select>
        </label>
        <label>Describe the movement, camera and sound
          <textarea value={aiPrompt} onChange={e=>setAiPrompt(e.target.value)} maxLength={1500}
            placeholder="Example: The subject slowly turns toward the camera. Hair moves gently in the wind, with soft ambient music and natural outdoor sounds."/>
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label>Resolution
            <select value={aiResolution} onChange={e=>setAiResolution(e.target.value as "720p"|"1080p")}>
              <option value="720p">720p · Standard</option>
              <option value="1080p">1080p · High quality</option>
            </select>
          </label>
          <label>Duration
            <select value={String(aiDuration)} onChange={e=>setAiDuration(Number(e.target.value) as 5|10|15)}>
              <option value="5">5 seconds</option><option value="10">10 seconds</option><option value="15">15 seconds</option>
            </select>
          </label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-4">
          <div><p className="text-sm font-medium">AI-generated audio · Enabled</p>
            <p className="text-xs text-slate-500">Audio is generated with the video.</p></div>
          <div className="text-right"><p className="text-xs text-slate-500">Estimated customer price</p>
            <p className="text-xl font-semibold">{aiCredits} credits · ${(aiCredits*0.10).toFixed(2)}</p>
            <p className="text-xs text-slate-500">Proposed pilot pricing</p></div>
        </div>
        <button type="button" disabled className="w-full">AI generation will be enabled after provider testing</button>
        <p className="text-xs text-slate-500">The estimate uses 4 credits per 5 seconds at 720p and 6 credits per 5 seconds at 1080p. No credits are charged by this preview.</p>
      </section>
      <form onSubmit={submit("jobs")}><h2>Storyboard export</h2>
        <label>Project<select aria-label="Project" name="project" required>{rows("projects").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Character notes<select name="character"><option value="">None</option>{rows("characters").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Scene notes<textarea name="prompt" required/></label>
        <label>Add image · {scenes.length}/18
          <select value="" disabled={scenes.length>=18} onChange={e=>setScenes([...scenes,{id:e.target.value,seconds:4,caption:""}])}>
            <option value="" disabled>Choose from Library</option>{options}
          </select>
        </label>
        {scenes.map(({id,seconds,caption},i)=><div key={i} className="flex flex-wrap items-center gap-1">
          <b>{i+1}. {id.slice(0,8)}</b>
          <label>Seconds<select value={seconds} onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,seconds:Number(e.target.value)}:s))}>
            {Array.from({length:10},(_,n)=><option key={n}>{n+1}</option>)}
          </select></label>
          <label>Caption<input value={caption} maxLength={80} onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,caption:e.target.value}:s))}/></label>
          <button type="button" disabled={!i} onClick={()=>setScenes(moveScene(scenes,i,-1))}>Earlier</button>
          <button type="button" disabled={i===scenes.length-1} onClick={()=>setScenes(moveScene(scenes,i,1))}>Later</button>
          <button type="button" className="light" onClick={()=>setScenes(scenes.filter((_,j)=>i!==j))}>Remove</button>
        </div>)}
        <p>Total duration · {scenes.reduce((sum,s)=>sum+s.seconds,0)} seconds</p>
        <label>Voice-over<select name="voice"><option value="">None</option>{tracks}</select></label>
        <label>Music<select name="music"><option value="">None</option>{tracks}</select></label>
        <p>Notes are saved for reference. Motion uses zoom and fades. Audio starts at zero and ends with the film.</p>
        <button disabled={!scenes.length||!rows("projects").length||user.balance<=user.reserved}>Export 720p · 1 credit</button>
      </form></>}
    {page==="Library"&&<><form onSubmit={submit("assets")}><label>JPEG or PNG up to 5 MB, or 16-bit PCM WAV up to 3 minutes and 36 MB<input type="file" accept="image/jpeg,image/png,audio/wav,.wav" name="file" required/></label><button>Upload</button></form>
      {rows("assets").map(a=><article key={a.id}><a href={"/api/assets/"+a.id}>Download {a.kind} {a.id.slice(0,8)}</a></article>)}</>}
    {page==="Characters"&&<><form onSubmit={submit("characters")}><label>Name<input name="name" required/></label>
      <label>Appearance, clothing, voice and personality<textarea name="bible" required/></label>
      <label>Portrait<select name="portrait"><option value="">No image</option>{options}</select></label><button>Save character</button></form>
      {rows("characters").map(a=><article key={a.id}><b>{a.name}</b> · {a.bible}</article>)}</>}
    {page==="Wallet"&&<><form onSubmit={submit("payments")}><h2>10 demo credits</h2><p>Use fictional references and test images only. Do not send money.</p>
      <label>Reference<input name="reference" required minLength={4}/></label><label>Test proof from Library<select name="proof" required>{options}</select></label><button>Submit for review</button></form>
      {rows("payments").map(a=><article key={a.id}>{a.reference} · {a.status}</article>)}
      {rows("wallet_transactions").map(a=><article key={a.id}>{a.event.split(":")[0]} · change {a.delta} · held change {a.held}</article>)}</>}
    {page==="Review"&&<>{!rows("admin").length&&"No pending reviews."}{rows("admin").map(a=><article key={a.id}>
      <a href={"/api/admin/proof/"+a.id}>{a.reference} · Download proof</a>
      {[true,false].map(ok=><button key={String(ok)} onClick={()=>confirm("Confirm decision?")&&act("admin/payment/"+a.id+"?approve="+ok)}>{ok?"Approve":"Reject"}</button>)}</article>)}
      <button onClick={()=>refresh().catch(e=>setNote(String(e)))}>Refresh</button></>}
    {page==="Settings"&&<form onSubmit={submit("recovery")}>
      <h2>Replace recovery code</h2><p>Creating a new code invalidates the old one immediately.</p>
      <label>Current password<input type="password" name="password" minLength={12} required/></label>
      <button>Generate new code</button>
    </form>}
    {page==="Admin"&&user.role==="admin"&&<>
      <button onClick={()=>refresh().catch(e=>setNote(String(e)))}>Refresh dashboard</button>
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
