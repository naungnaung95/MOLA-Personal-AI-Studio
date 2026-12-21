"use client"
import StoryboardPreview from "./StoryboardPreview"
import "./studio.css"
import {BillingReview,CreditActivity} from "./Billing"
import ProviderPanel from "./ProviderPanel"
import {Topup,PaymentHistory,Review} from "./Topups"
import Customer from "./Customer"
import Identity from "./Identity"
import "./sky.css"
import Wan from "./Wan"
import {registrationError} from "./registration"
import {moveScene,sceneCaptions} from "./story"
import {useEffect,useRef,useId,useState,FormEvent} from "react"

type User = {created:number,wavespeed_enabled?:boolean,admin_free?:boolean,kie_enabled?:boolean,ai_video:boolean,id:string,email:string,role:string,balance:number,reserved:number}
type Item = {credits:number,method:string,owner:string,job_status?:string,id:string,name:string,kind:string,status:string,progress?:number,created:number,portrait?:string,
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
    if(path==="topups"&&res.status===409)throw Error("Check for a duplicate reference or five requests already pending.")
    if(path==="topups"&&res.status===422)throw Error("Check the reference and upload a valid JPG or PNG.")
    if(path.startsWith("admin/payment/")&&res.status===422)throw Error("The verified reference or amount does not match. No credits added.")
    if(path.startsWith("admin/payment/")&&res.status===409)throw Error("Refresh requests and check the account or previous decision.")
    if(path==="wan"&&res.status===429){
      const detail=await res.json().catch(()=>null)
      throw Error(detail?.detail==="Daily Wan limit reached"?"Daily AI video limit reached. Resets at 00:00 UTC (06:30 Myanmar).":"Too many requests. Try again later.")
    }
    if((path==="admin/wan"||path==="wan")&&res.status===409)throw Error("Check your balance, existing jobs and pending invoices before retrying.")
    if(path.startsWith("admin/manual/")&&res.status===409)throw Error("Check the payment reference and available credits. This adjustment was not applied.")
    if(path.startsWith("admin/providers/recover/"))throw Error("Result check unavailable. Refresh invoices and check worker status.")
    if(path.startsWith("admin/reconcile/")&&res.status===409)throw Error("This job is active or already settled. Refresh the dashboard.")
    if((path==="admin/wan"||path==="wan")&&res.status===503)throw Error("Provider unavailable. Check the selected worker.")
    if(path.startsWith("projects/")&&res.status===409)throw Error("Finish active jobs and resolve pending invoices before deleting this session.")
    if (path.startsWith("assets/") && res.status===409)
      throw Error("This media is still used by a payment or an active export.")
    throw Error(({401:"Please sign in again.",409:"Check your credits or duplicate submission.",
      422:"Check your fields and image format.",413:"Storage or file limit exceeded."} as Record<number,string>)[res.status] || "Request failed. Try again.")
  }
  return res.json().catch(()=>{throw Error("Unexpected response ("+path.split("/")[0]+"). Reopen the preview.")})
}

const creditPacks=[50,100,250,500,1000]
const creditsPerUsdt=10
const pilotKyatsPerCredit=5000 / creditsPerUsdt

function PaymentSimulator(){
  const [busy,setBusy]=useState(false)
  const [result,setResult]=useState("")
  async function run(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    const fields=new FormData(event.currentTarget)
    setBusy(true)
    setResult("")
    try{
      const data=await api("admin/simulate-payment",{
        method:fields.get("method"),credits:Number(fields.get("credits")),scenario:fields.get("scenario")
      })
      setResult(data.due.toLocaleString("en-US")+" "+data.currency+" due · "+data.status+
        " · "+data.simulated_credits+" simulated credits"+
        (data.deliveries===2?" from two identical notifications":""))
    }catch{
      setResult("Simulation unavailable. Check your admin session and API version.")
    }finally{setBusy(false)}
  }
  return <section className="content-card">
    <h2>Payment simulator</h2>
    <p className="wallet-warning">Admin test only. Prices are fictional. No money moves and your balance stays the same.</p>
    <form onSubmit={run} onChange={()=>setResult("")}>
      <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(160px,1fr))",gap:12,marginBottom:16}}>
        <label>Method<select disabled={busy} name="method">
          <option value="kbzpay">Manual KPay · MMK</option><option value="usdt">USDT · simulated</option>
        </select></label>
        <label>MOLA credits<select disabled={busy} name="credits">
          {creditPacks.map(n=><option key={n} value={n}>{n}</option>)}
        </select></label>
        <label>Payment scenario<select disabled={busy} name="scenario">
          <option value="confirmed">Confirmed</option><option value="pending">Pending</option>
          <option value="underpaid">Underpaid</option><option value="duplicate">Duplicate notification</option>
          <option value="failed">Failed</option>
        </select></label>
      </div>
      <button type="submit" disabled={busy}>{busy?"Simulating…":"Run simulation"}</button>
      <p role="status">{result}</p>
    </form>
  </section>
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

function Glyph({name}:{name:string}){
  const paths:Record<string,string>={
    home:"M3 10l9-7 9 7v10H15v-7H9v7H3z",
    studio:"M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
    characters:"M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 8v6 M23 11h-6",
    library:"M3 5h18v14H3z M7 15l3-3 3 3 2-2 3 3 M8 9h.01",
    wallet:"M3 6h18v14H3z M3 8V5a2 2 0 0 1 2-2h14 M16 13h5 M17 13h.01",
    history:"M3 12a9 9 0 1 0 3-6.7L3 8 M3 3v5h5 M12 7v5l3 2",
    settings:"M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-1.8 1.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5v.2h-2.6v-.2a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1-1.8-1.8.1-.1A1.7 1.7 0 0 0 8 15a1.7 1.7 0 0 0-1.5-1H6.3v-2.6h.2a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1 1.8-1.8.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.5v-.2H15v.2a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1 1.8 1.8-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.2v2.6h-.2a1.7 1.7 0 0 0-1.5 1z",
    review:"M8 4h8 M8 8h8 M8 12h5 M5 3h14v18H5z",
    profile:"M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21v-2a8 6 0 0 1 16 0v2",
    admin:"M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M9 12l2 2 4-4",
    logout:"M10 17l5-5-5-5 M15 12H3 M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7",
    upload:"M12 16V4 M7 9l5-5 5 5 M4 16v4h16v-4",
    plus:"M12 5v14 M5 12h14",
    film:"M4 4h16v16H4z M4 9h16 M9 4v5 M15 4v5 M9 9v11 M15 9v11",
    image:"M4 4h16v16H4z M8 14l3-3 5 5 2-2 2 2 M9 8h.01",
    download:"M12 3v12 M7 10l5 5 5-5 M4 19v2h16v-2",
    trash:"M4 7h16 M10 11v6 M14 11v6 M5 7l1 14h12l1-14 M9 7V4h6v3",
    clock:"M12 8v4l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
    spark:"M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z",
    arrow:"M5 12h14 M13 6l6 6-6 6",
    chevron:"M6 9l6 6 6-6"
  }
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]||paths.spark}/></svg>
}

function CreatorDirectory({refresh}:{refresh:()=>Promise<void>}){
  const [query,setQuery]=useState("")
  const [owner,setOwner]=useState<Item>()
  const [offset,setOffset]=useState(0)
  const [result,setResult]=useState<{rows:Item[],more:boolean}>()
  const [error,setError]=useState(false)
  const path="admin/profiles"+(owner?"/"+owner.id+"?":"?q="+encodeURIComponent(query)+"&")+"offset="+offset
  useEffect(()=>{
    let active=true
    setResult(undefined);setError(false)
    const timer=setTimeout(()=>api(path).then(r=>{if(active)setResult(r)}).catch(()=>{if(active)setError(true)}),150)
    return ()=>{active=false;clearTimeout(timer)}
  },[path])
  const step=owner?12:20
  return <section className="content-card directory">
    <div className="studio-tools"><h2>{owner?owner.email:"Creator profiles"}</h2>
      {owner?<button className="text-action" onClick={()=>{setOwner(undefined);setOffset(0)}}>All profiles</button>:
      <input type="search" aria-label="Search creator profiles" maxLength={120} placeholder="Search by email or MOLA ID" value={query} onChange={e=>{setOffset(0);setQuery(e.target.value)}}/>}
    </div>
    {owner?.role==="customer"&&<Customer key={owner.id} owner={owner.id} request={api} refresh={refresh}/>}
    {error?<p role="alert">Could not load profiles. Reopen Admin to try again.</p>:!result?<p>Loading…</p>:
      !result.rows.length?<p>{owner?"No available creations.":"No matching creators."}</p>:
      owner?<div className="library-grid">{result.rows.map(v=><article className="media-card" key={v.id}>
        <video controls playsInline preload="none" aria-label={"Creation "+v.id.slice(0,8)} src={"/api/admin/profiles/"+owner.id+"/videos/"+v.id}/>
        <p>{new Date(v.created*1000).toLocaleString()}</p>
      </article>)}</div>:result.rows.map(u=><button className="creator-link" key={u.id} onClick={()=>{setOffset(0);setOwner(u)}}>
        <span><b>{u.email}</b><small>{u.role} · {u.suspended?"Suspended":"Active"}</small></span><span>View profile →</span>
      </button>)}
    <div className="studio-tools">
      {offset>0&&<button className="text-action" onClick={()=>setOffset(offset-step)}>Previous</button>}
      {result?.more&&<button className="text-action" onClick={()=>setOffset(offset+step)}>Next</button>}
    </div>
  </section>
}

export default function Home(){
  const [user,setUser]=useState<User>()
  const [lists,setLists]=useState<Lists>({})
  const [page,setPage]=useState("Studio")
  useEffect(()=>{window.scrollTo(0,0)},[page])
  const photoInput=useRef<HTMLInputElement>(null)
  const [projectId,setProjectId]=useState("")
  const [uploadNote,setUploadNote]=useState("")
  const [dragging,setDragging]=useState(false)
  const [register,setRegister]=useState(false)
  const [reset,setReset]=useState(false)
  const [recovery,setRecovery]=useState("")
  const [note,setNote]=useState("")
  const [busy,setBusy]=useState(false)
  const [useAI,setUseAI]=useState(false)
  const ai=useAI && !!user?.ai_video
  const [ratio,setRatio]=useState("16:9")
  const [scenes,setScenes]=useState<{id:string,seconds:number,caption:string}[]>([])
  const totalSeconds=ai?5*scenes.length:scenes.reduce((sum,s)=>sum+s.seconds,0)
  const [portrait,setPortrait]=useState("")
  const [key,setKey]=useState("")
  const [ready,setReady]=useState(false)
  const rows=(table:string)=>lists[table]||[]
  const [exportId,setExportId]=useState("")
  const activeExport=rows("jobs").find(j=>j.status==="queued"||j.status==="running")
  const tracked=rows("jobs").find(j=>j.id===exportId)
  const currentExport=tracked && (tracked.status==="running"||tracked.status==="queued")
    ? tracked : activeExport || (scenes.length ? undefined : tracked)
  const exporting=!!activeExport||rows("jobs").some(j=>/^(kie|wave)_/.test(j.status))
  const percent=currentExport?.status==="complete"?100:currentExport?.progress??0
  const exportLabel=currentExport?.status==="failed"?(user?.role==="admin"?"Export failed. For AI jobs, check Invoice review before retrying.":"Export failed. Please try again."):
    currentExport?.status==="complete"?"Export complete":
    currentExport?.status==="queued"?"Waiting to export":
    currentExport?.status==="running"?(percent>=90?"Finishing video…":"Exporting video…"):
    "Export progress"
  useEffect(()=>{
    if(activeExport && currentExport && currentExport.id!==exportId)setExportId(currentExport.id)
  },[activeExport,currentExport,exportId])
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
    let pending=false
    const timer=setInterval(async()=>{
      if(pending)return
      pending=true
      try {
        const [me,studio]=await Promise.all([api("me"),api("studio")])
        if(live){setUser(me);setLists(prev=>({...prev,...studio}))}
      } catch(e){if(live)setNote(String(e))}
      finally{pending=false}
    },exporting?1500:6000)
    return ()=>{live=false;clearInterval(timer)}
  },[user?.email,exporting,exportId])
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
      if(path==="jobs"){setExportId(result.id);setKey(crypto.randomUUID());setScenes([]);setUseAI(false)}
      form?.reset()
      if(path==="characters")setPortrait("")
      if(path==="projects")setProjectId(result.id)
      await refresh()
      setNote(path==="jobs"?"":"Saved")
    } catch(e){setNote(String(e))}
    finally{setBusy(false)}
  }
  const currentProject=rows("projects").find(p=>p.id===projectId)||rows("projects")[0]
  async function deleteSession(id:string){
    const project=rows("projects").find(p=>p.id===id)
    if(!project||busy||!confirm("Delete session “"+project.name+"”? This removes the project from Studio and AI Video. Saved media and job history will stay in your account."))return false
    setBusy(true)
    try{
      await api("projects/"+id,undefined,false,"DELETE")
      if(currentProject?.id===id){setScenes([]);setProjectId("");setUploadNote("");setKey(crypto.randomUUID())}
      setLists(prev=>({...prev,projects:prev.projects.filter(p=>p.id!==id)}))
      setNote("Session deleted. Your saved media is in Profile.")
      return true
    }catch(e){setNote(e instanceof Error?e.message:"Could not delete session.");return false}
    finally{setBusy(false)}
  }
  async function addPhoto(file?:File){
    if(!file||busy||scenes.length>=(ai?1:18))return
    if(!["image/jpeg","image/png"].includes(file.type)||file.size>5_000_000){
      setUploadNote("Choose a JPG or PNG up to 5 MB.")
      return
    }
    const fd=new FormData()
    fd.set("file",file)
    setBusy(true)
    setUploadNote("Uploading photo…")
    try{
      const saved=await api("assets",fd)
      setScenes(prev=>[...prev,{id:saved.id,seconds:4,caption:""}])
      setUploadNote("")
      await refresh().catch(()=>setUploadNote("Photo added. Your profile will refresh shortly."))
    }catch(e){setUploadNote(e instanceof Error?e.message:"Upload failed. Please try again.")}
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
        if(ai && (scenes.length!==1 || !String(data.prompt||"").trim())){
          setNote("Choose one photo and describe the motion.")
          return
        }
        if(!confirm(ai
          ? "Send this photo and prompt to fal for a 5-second video? This "+(user?.admin_free?"uses 0 MOLA credits":"reserves 1 MOLA credit")+" and may cost the operator about US$0.50, even if the export fails. Confirm you have permission to share the photo."
          : user?.admin_free ? "Export for 0 MOLA credits as admin?" : "Reserve 1 demo credit for this export?"))return
        if(ai)return void act(path,{...data,key,ai_consent:true,seconds:5,images:[scenes[0].id],captions},form)
        return void act(path,{...data,prompt:data.prompt||"Storyboard",key,seconds:4,durations:scenes.map(s=>s.seconds),images:scenes.map(s=>s.id),captions},form)
      }
      void act(path,path==="assets"?fd:data,form)
    }
  }
  const status=<p className="status-message" role="status">{note}</p>
  if(!ready)return <main className="loading-screen"><div className="loading-mark">◒</div><p>Opening MOLA…</p></main>
  if(recovery)return <main className="welcome recovery-screen"><strong className="login-brand">◒ MOLA / 02</strong><h2>Save your new recovery code</h2>
    <p>Store this code privately in your password manager. It works once and replaces any earlier code. You cannot view it again.</p>
    <article><code>{recovery}</code></article>
    <button onClick={()=>setRecovery("")}>{user?"Saved · Return to settings":"Saved · Sign in"}</button></main>
  if(!user)return <main className="welcome login-screen"><strong className="login-brand">◒ MOLA / 02</strong>
    <h1>Your next film<br/>starts here.</h1><p>MOLA Creative Studio</p>
    <form key={reset?"reset":register?"register":"login"} onSubmit={submit(reset?"reset":register?"register":"login")}>
      <h2>{reset?"Reset password":register?"Create your account":"Welcome back"}</h2>
      {register&&<p>Your creator profile will use the part of your email before @ as its display name.</p>}
      <label>Email<input type="email" name="email" autoComplete="username" required/></label>
      {reset&&<label>Single-use recovery code<input name="code" type="password" required autoComplete="off"/></label>}
      <PasswordField label={reset?"New password · 12+ characters":"Password · 12+ characters"}
        creating={register||reset} busy={busy}/>
      <button disabled={busy}>{reset?"Reset password":register?"Create account":"Sign in"}</button>
      {!reset&&<button type="button" className="light" onClick={()=>setRegister(!register)}>{register?"Use existing account":"Register"}</button>}
      {!register&&<button type="button" className="light" onClick={()=>setReset(!reset)}>{reset?"Back to login":"Forgot password?"}</button>}
    </form>{status}</main>
  const pages=["Dashboard","Studio","AI Video","Characters","Profile","Wallet","History","Settings",...(user.role==="admin"?["Review","Admin"]:[])]
  const navIcon:Record<string,string>={Dashboard:"home","AI Video":"spark",Studio:"studio",Characters:"characters",Profile:"profile",Wallet:"wallet",History:"history",Settings:"settings",Review:"review",Admin:"admin"}
  const subtitles:Record<string,string>={
    "AI Video":"Generate a clip from an image or a text prompt.",
    Dashboard:"Your projects, media and credits.",
    Studio:"Arrange photos, preview your scenes and export a film.",
    Characters:"Keep your recurring characters and visual notes in one place.",
    Profile:"Your creations and saved media.",
    Wallet:"Your credits and account transactions.",
    History:"Your previous video exports.",
    Settings:"Manage your account security.",
    Review:"Review submitted payment requests.",
    Admin:"Manage customer accounts and studio operations."
  }
  const available=user.balance-user.reserved
  return <div className="app-shell" data-page={page}>
    <aside className="sidebar">
      <a className="brand" href="#" onClick={e=>{e.preventDefault();setPage("Studio")}}>
        <span className="brand-mark"><Glyph name="film"/></span>
        <span className="brand-copy"><b>MOLA</b><small>CREATIVE STUDIO</small></span>
        <span className="brand-version">02</span>
      </a>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="nav-group" aria-label="Workspace">
        {pages.filter(p=>["Dashboard","AI Video","Studio","Characters","Profile"].includes(p)).map(p=>
          <button key={p} className="nav-link" aria-current={page===p?"page":undefined}
            onClick={()=>{setPage(p);setNote("")}}>
            <Glyph name={navIcon[p]}/><span>{p}</span>
            {p==="AI Video"&&exporting&&<span className="nav-dot"/>}
          </button>)}
      </nav>
      <div className="workspace-label secondary-label">YOUR ACCOUNT</div>
      <nav className="nav-group" aria-label="Account">
        {pages.filter(p=>["Wallet","History","Settings"].includes(p)).map(p=>
          <button key={p} className="nav-link" aria-current={page===p?"page":undefined}
            onClick={()=>{setPage(p);setNote("")}}>
            <Glyph name={navIcon[p]}/><span>{p}</span>
          </button>)}
      </nav>
      {user.role==="admin"&&<>
        <div className="workspace-label secondary-label">MANAGEMENT</div>
        <nav className="nav-group" aria-label="Management">
          {pages.filter(p=>["Review","Admin"].includes(p)).map(p=>
            <button key={p} className="nav-link" aria-current={page===p?"page":undefined}
              onClick={()=>{setPage(p);setNote("");void refresh().catch(e=>setNote(String(e)))}}>
              <Glyph name={navIcon[p]}/><span>{p}</span>
            </button>)}
        </nav>
      </>}
      <div className="sidebar-bottom">
        <div className="sidebar-profile">
          <span className="profile-avatar">{user.email.slice(0,1).toUpperCase()}</span>
          <span className="profile-copy"><b>{user.email}</b><small>{user.role==="admin"?"Administrator":"MOLA member"}</small></span>
        </div>
        <button className="signout-button" onClick={()=>act("logout")}><Glyph name="logout"/><span>Sign out</span></button>
      </div>
    </aside>

    <main className="app-main">
      <header className="topbar">
        <div className="topbar-heading">
          <span className="eyebrow">MOLA STUDIO <span>/</span> {page.toUpperCase()}</span>
          <h1>{page}</h1>
          <p>{subtitles[page]}</p>
        </div>
        <div className="topbar-tools">
          <button className="credit-pill" aria-label="Open credit wallet" onClick={()=>setPage("Wallet")}><span className="credit-icon"><Glyph name="spark"/></span>
            <span><b>{user.admin_free?"Admin":available}</b><small>{user.admin_free?"0 MOLA per video":"credits available"}</small></span>
          </button>
          <button className="mobile-signout" aria-label="Sign out" onClick={()=>act("logout")}><Glyph name="logout"/></button>
        </div>
      </header>

      <section className="content-area">
        {note&&status}
        <fieldset disabled={busy} className="content-fieldset">
          <div hidden={page!=="AI Video"}>
            <Wan admin={user.role==="admin"} deleteSession={deleteSession} visible={page==="AI Video"} kie={!!user.kie_enabled} wave={!!user.wavespeed_enabled}
              projects={rows("projects")} images={images} jobs={rows("jobs")}
              available={available} free={!!user.admin_free}
              library={()=>setPage("Profile")}
              request={async(path,data)=>{
                setNote("")
                const saved=await api(path,data)
                await refresh().catch(()=>setNote("Saved. Refresh to see the latest status."))
                return saved.id
              }}/>
          </div>
          {page==="Dashboard"&&<div className="page-stack dashboard">
            <section className="sky-hero">
              <span className="eyebrow">CREATOR WORKSPACE</span>
              <h2>Welcome, {user.email.split("@")[0]}</h2>
              <p>Start with a photo, a prompt or a storyboard.</p>
              <div className="sky-actions">
                <button className="primary-button" onClick={()=>setPage("AI Video")}><Glyph name="spark"/> Create AI video</button>
                <button className="subtle-button" onClick={()=>setPage("Studio")}><Glyph name="film"/> Open Studio</button>
              </div>
            </section>
            <Identity id={user.id}/>
            <div className="dashboard-links">
              {[
                ["Wallet","Available credits",available,"wallet"],
                ["Studio","Project sessions",rows("projects").length,"studio"],
                ["Profile","Saved photos",images.length,"image"],
                ["Profile","Saved videos",rows("assets").filter(a=>a.kind==="video").length,"film"]
              ].map(([destination,label,value,icon])=>
                <button className="metric-link" key={label} onClick={()=>setPage(String(destination))}>
                  <Glyph name={String(icon)}/><span>{label}<strong>{value}</strong></span><Glyph name="arrow"/>
                </button>)}
            </div>
            {(rows("assets").length===100||rows("projects").length===100)&&<small>Counts reflect up to 100 recent projects and 100 recent media files.</small>}
            <section className="content-card">
              <div className="studio-tools"><h2>Recent projects</h2><button className="text-action" onClick={()=>setPage("Studio")}>New project <Glyph name="plus"/></button></div>
              {!rows("projects").length&&<p>Create a project in Studio to start organizing your scenes.</p>}
              {rows("projects").slice(0,4).map(p=><button className="session-link" key={p.id}
                onClick={()=>{setProjectId(p.id);setPage("Studio")}}>
                <Glyph name="film"/><b>{p.name}</b><span>{new Date(p.created*1000).toLocaleDateString()}</span><Glyph name="arrow"/>
              </button>)}
            </section>
            <section className="content-card">
              <div className="studio-tools"><h2>Latest videos</h2><button className="text-action" onClick={()=>setPage("Profile")}>Open Profile <Glyph name="arrow"/></button></div>
              {!rows("assets").some(a=>a.kind==="video")&&<p>Your completed videos will appear here.</p>}
              <div className="dashboard-videos">{rows("assets").filter(a=>a.kind==="video").slice(0,3).map(a=>
                <div key={a.id}><video controls playsInline preload="metadata" src={"/api/assets/"+a.id+"/preview"} aria-label={"Video "+a.id.slice(0,8)}/>
                  <a href={"/api/assets/"+a.id}><Glyph name="download"/> Download · {new Date(a.created*1000).toLocaleDateString()}</a>
                </div>)}</div>
            </section>
          </div>}
          {page==="Studio"&&<div className="film-studio" data-workspace="studio-pro">
            <section className="content-card project-bar">
              <div className="studio-tools"><b>Project session</b>
                {currentProject&&<button type="button" className="delete-asset" onClick={()=>void deleteSession(currentProject.id)}>Delete session</button>}
              </div>
              <label>Project<select aria-label="Project" name="project" form="storyboard-export" required
                value={currentProject?.id||""}
                onChange={e=>setProjectId(e.target.value)}>
                    {rows("projects").length===0?<option value="">Create a project first</option>:rows("projects").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
                  </select></label>
              <form className="project-form" onSubmit={submit("projects")}>
                <label className="field-grow">Project name<input name="name" placeholder="Name your next film" maxLength={100} required/></label>
                <button className="primary-button" type="submit"><Glyph name="plus"/> Create project</button>
              </form>
            </section>
            <form id="storyboard-export" className="storyboard-form" onSubmit={submit("jobs")}>
              <div className="edit-column">
                <input type="file" ref={photoInput} hidden accept="image/jpeg,image/png" aria-label="Upload storyboard photo"
                  onChange={e=>{const file=e.target.files?.[0];e.target.value="";void addPhoto(file)}}/>
                <StoryboardPreview onUpload={()=>photoInput.current?.click()} scenes={scenes} ai={ai} ratio={ratio} key={JSON.stringify([ai,scenes.map(s=>[s.id,s.seconds])])}/>
                <section className={"content-card source-bin"+(dragging?" dragging":"")}
                  onDragOver={e=>{e.preventDefault();setDragging(true)}}
                  onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node|null))setDragging(false)}}
                  onDrop={e=>{
                    e.preventDefault();setDragging(false)
                    if(e.dataTransfer.files.length!==1){setUploadNote("Drop one photo at a time.");return}
                    if(scenes.length>=(ai?1:18)){setUploadNote("Remove a scene before adding another.");return}
                    void addPhoto(e.dataTransfer.files[0])
                  }}>
                  <div className="studio-line">
                    <h2>Photos</h2>
                    <span className="count-pill">{scenes.length} / {ai?1:18} scenes</span>
                    <button className="text-action" type="button" onClick={()=>photoInput.current?.click()} disabled={scenes.length>=(ai?1:18)}><Glyph name="upload"/> Add photo</button>
                  </div>
                  <div className="image-picker" role="group" aria-label="Choose scene images from Profile">
                  <button className={"import-scene"+(!images.length?" first-photo":"")} type="button"
                    disabled={scenes.length>=(ai?1:18)} onClick={()=>photoInput.current?.click()}>
                    <Glyph name="upload"/><b>Upload photo</b><small>{images.length?"JPG or PNG":"or drop one here · JPG or PNG up to 5 MB"}</small>
                  </button>
                  {images.map(a=>{
                    const added=scenes.filter(s=>s.id===a.id).length
                    return <button type="button" key={a.id}
                      className={"image-choice"+(added?" is-selected":"")}
                      aria-pressed={added>0} disabled={scenes.length>=(ai?1:18)}
                      onClick={()=>setScenes([...scenes,{id:a.id,seconds:4,caption:""}])}>
                      <span className="image-choice-preview"><img src={"/api/assets/"+a.id+"/preview"} alt={"Preview of image "+a.id.slice(0,8)} loading="lazy"/></span>
                      <span className="image-choice-meta"><b>Image {a.id.slice(0,8)}</b><small>{added?("Added "+added+" time"+(added===1?"":"s")):"Add to storyboard"}</small></span>
                      <span className="add-indicator">{added?"✓":"+"}</span>
                    </button>
                  })}
                </div>
                  {uploadNote&&<p role="status" className="upload-note">{uploadNote}</p>}
                </section>
                {scenes.length>0&&<div className="scene-list content-card">
                  <div className="scene-picker-heading"><div><h3>Your scenes</h3><p>Adjust timing, captions and order.</p></div><span className="count-pill">{totalSeconds} sec total</span></div>
                  {scenes.map(({id,seconds,caption},i)=><div key={i} className="scene-row">
                    <div className="scene-thumb-wrap"><img src={"/api/assets/"+id+"/preview"} alt={"Scene "+(i+1)+" preview"} loading="lazy"/><span className="scene-index">{String(i+1).padStart(2,"0")}</span></div>
                    <div className="scene-fields">
                      <div className="scene-title-row"><b>Scene {i+1}</b><span>Image {id.slice(0,8)}</span></div>
                      <div className="scene-controls">
                        <label>Duration<select disabled={ai} value={ai?5:seconds} onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,seconds:Number(e.target.value)}:s))}>
                          {Array.from({length:10},(_,n)=><option key={n} value={n+1}>{n+1} sec</option>)}
                        </select></label>
                        <label className="caption-field">Caption (optional)<input value={caption} maxLength={80} placeholder="Add a short caption…" onChange={e=>setScenes(scenes.map((s,j)=>j===i?{...s,caption:e.target.value}:s))}/></label>
                      </div>
                      <div className="scene-actions">
                        <button type="button" className="subtle-button" disabled={!i} onClick={()=>setScenes(moveScene(scenes,i,-1))}>Move earlier</button>
                        <button type="button" className="subtle-button" disabled={i===scenes.length-1} onClick={()=>setScenes(moveScene(scenes,i,1))}>Move later</button>
                        <button type="button" className="danger-text-button" onClick={()=>setScenes(scenes.filter((_,j)=>i!==j))}>Remove scene</button>
                      </div>
                    </div>
                  </div>)}
                </div>}
              </div>
              <aside className="content-card output-settings">
                <div className="export-settings">
                  <div className="studio-line"><h2>Export settings</h2><Glyph name="settings"/></div>
                  {user.ai_video&&<label>Video mode
                  <select value={ai?"ai":"local"} onChange={e=>setUseAI(e.target.value==="ai")}>
                    <option value="local">Storyboard · Local zoom and fade</option>
                    <option value="ai" disabled={scenes.length>1}>AI motion · One photo · 5 seconds · Paid</option>
                  </select>
                  <small>{ai?"Only your photo and motion prompt go to fal. Captions and sound are added in MOLA.":scenes.length>1?"Keep one scene to enable AI motion.":""}</small>
                </label>}
                  <label>Character (optional)<select name="character"><option value="">No character</option>{rows("characters").map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
                  <div className="form-grid export-grid">
                    <label>Frame ratio<select name="frame_ratio" value={ratio} onChange={e=>setRatio(e.target.value)}>
                      <option value="16:9">16:9 · Landscape (YouTube)</option>
                      <option value="9:16">9:16 · Portrait (TikTok / Reels)</option>
                    </select></label>
                    <label>{ai?"Motion prompt":"Scene notes (optional)"}<textarea name="prompt" required={ai} maxLength={ai?1500:3000} placeholder="Describe the mood, style or visual direction…"/></label>
                  </div>
                  <div className="audio-grid">
                    <label>Voice-over<select name="voice"><option value="">No voice-over</option>{tracks}</select></label>
                    <label>Music<select name="music"><option value="">No music</option>{tracks}</select></label>
                  </div>
                </div>
                <div className="export-footer">
                  <div className="export-summary"><span className="export-summary-icon"><Glyph name="film"/></span><span><b>720p · MP4</b><small>{scenes.length?(ai?"AI motion":scenes.length+(scenes.length===1?" scene":" scenes"))+" · "+totalSeconds+" seconds":"Add at least one image to continue"}</small></span></div>
                  <button className="primary-button export-button" disabled={busy||!scenes.length||!rows("projects").length||(!user.admin_free && available<=0)}><Glyph name="spark"/> {ai?"Generate AI video":"Export video"} <span className="button-cost">{user.admin_free?"0 MOLA credits":"1 credit"}</span></button>
                </div>
                <div className="export-progress">
                  <div role="status"><span>{exportLabel}</span><strong>{percent}%</strong></div>
                  <progress aria-label="Video export progress" max={100} value={percent}/>
                </div>
                {currentExport?.status==="complete"&&currentExport.result&&<a className="studio-download" href={"/api/assets/"+currentExport.result}><Glyph name="download"/> Download MP4</a>}
                <p className="fine-print export-notice">{ai?"AI generation uses fal. Check Invoice review before repeating a failed job.":"Your video uses gentle zoom and fade motion."} You can preview and download completed exports in your Profile. Photos and videos are automatically removed after 30 days.</p>
              </aside>
            </form>
          </div>}

          {page==="Profile"&&<div className="page-stack media-library-layout">
            <header className="creator-hero">
              <span className="creator-avatar">{user.email[0].toUpperCase()}</span>
              <div><span className="eyebrow">CREATOR PROFILE</span>
                <h2>{user.email.split("@")[0]}</h2><p>{user.email} · Joined {new Date(user.created*1000).toLocaleDateString()}</p>
                <small>Only you and administrators can view your creations.</small>
              </div>
              <button className="primary-button" onClick={()=>setPage("AI Video")}>Create video <Glyph name="arrow"/></button>
            </header>
            <Identity id={user.id}/>
            <header className="media-page-heading">
              <div><span className="eyebrow">YOUR PORTFOLIO</span><h1>My creations</h1><p>Your finished videos and source files, organized in one place.</p></div>
              <span className="count-pill">{rows("assets").length} {rows("assets").length===1?"item":"items"}</span>
            </header>
            <section className="content-card media-library-panel output-panel">
              <div className="library-heading-row"><div><h2>Video Exports</h2><p>Finished videos ready to preview and download.</p></div><span className="count-pill">{rows("assets").filter(a=>a.kind==="video").length} videos</span></div>
              {!rows("assets").some(a=>a.kind==="video")?<div className="empty-state media-empty"><span className="empty-icon"><Glyph name="film"/></span><h3>No finished videos yet</h3><p>Your exported videos will appear here when rendering is complete.</p><button className="text-action" onClick={()=>setPage("Studio")}>Create a video <Glyph name="arrow"/></button></div>:
                <div className="library-grid">{rows("assets").filter(a=>a.kind==="video").map(a=>
                  <article key={a.id} className="library-video-card media-card">
                    <div className="video-preview"><video controls playsInline preload="metadata" src={"/api/assets/"+a.id+"/preview"} aria-label={"Play video "+a.id.slice(0,8)}>Your browser does not support video playback.</video></div>
                    <div className="media-card-info"><div className="media-title"><b>Video {a.id.slice(0,8)}</b><span className="media-type video-type">VIDEO</span></div>
                      <p>Expires {new Date((a.created+2592000)*1000).toLocaleDateString()}</p>
                      <div className="media-actions"><a href={"/api/assets/"+a.id}><Glyph name="download"/> Download</a>
                        <button type="button" className="delete-asset" disabled={busy} onClick={()=>void removeAsset(a.id,"video")}><Glyph name="trash"/> Delete video</button></div>
                    </div>
                  </article>)}</div>}
            </section>

            <section className="content-card media-library-panel import-panel">
              <div className="library-heading-row"><div><h2>Media Library</h2><p>Photos and audio you can reuse in any storyboard.</p></div><span className="count-pill">{rows("assets").filter(a=>a.kind==="image"||a.kind==="audio").length} items</span></div>
              <form className="upload-form" onSubmit={submit("assets")}>
                <div className="upload-dropzone">
                  <span className="upload-icon"><Glyph name="upload"/></span>
                  <div><b>Add photos or audio</b><small>Choose files from your device · JPG/PNG up to 5 MB · WAV up to 36 MB</small></div>
                  <input type="file" accept="image/jpeg,image/png,audio/wav,.wav" name="file" aria-label="Choose photos or audio" required/>
                </div>
                <button className="primary-button" aria-label="Upload media"><Glyph name="upload"/> Upload media</button>
              </form>
              {!rows("assets").some(a=>a.kind==="image"||a.kind==="audio")?<div className="empty-state media-empty"><span className="empty-icon"><Glyph name="library"/></span><h3>Your import library is empty</h3><p>Upload photos or audio files to use them in your projects.</p></div>:
                <div className="library-grid">{rows("assets").filter(a=>a.kind==="image"||a.kind==="audio").map(a=>a.kind==="image"?
                  <article key={a.id} className="library-image-card media-card">
                    <a className="library-preview" href={"/api/assets/"+a.id+"/preview"} target="_blank" rel="noopener noreferrer">
                      <img src={"/api/assets/"+a.id+"/preview"} alt={"Uploaded image "+a.id.slice(0,8)} loading="lazy"/>
                    </a>
                    <div className="media-card-info"><div className="media-title"><b>Image {a.id.slice(0,8)}</b><span className="media-type">PHOTO</span></div>
                      <p>Expires {new Date((a.created+2592000)*1000).toLocaleDateString()}</p>
                      <div className="media-actions"><a href={"/api/assets/"+a.id}><Glyph name="download"/> Download</a>
                        <button type="button" className="delete-asset" disabled={busy} onClick={()=>void removeAsset(a.id,"image")}><Glyph name="trash"/> Delete photo</button></div>
                    </div>
                  </article>:
                  <article key={a.id} className="media-card audio-card"><span className="upload-icon"><Glyph name="film"/></span><div><b>Audio {a.id.slice(0,8)}</b><a href={"/api/assets/"+a.id}>Download audio</a></div></article>)}</div>}
            </section>
            <p className="retention-note"><Glyph name="clock"/> Photos and videos expire 30 days after upload or export. Audio files are kept.</p>
          </div>}

          {page==="Characters"&&<div className="page-stack">
            <section className="content-card">
              <div className="section-heading"><span className="step-number">01</span><div><h2>Create a character</h2><p>Save a character description and optional portrait for your projects.</p></div></div>
              <form className="character-form" onSubmit={submit("characters")}>
                <label>Name<input name="name" placeholder="Character name" required/></label>
                <label>Appearance and personality<textarea name="bible" placeholder="Describe appearance, clothing, voice and personality…" required/></label>
                <label>Portrait (optional)<select name="portrait" value={portrait} onChange={e=>setPortrait(e.target.value)}><option value="">No portrait</option>{options}</select></label>
                {portrait&&<div className="portrait-preview"><img src={"/api/assets/"+portrait+"/preview"} alt="Selected character portrait" loading="lazy"/><span>Selected portrait</span></div>}
                <button className="primary-button"><Glyph name="plus"/> Save character</button>
              </form>
            </section>
            <div className="library-heading-row"><div><h2>Your characters</h2><p>Character notes saved for future storyboards.</p></div><span className="count-pill">{rows("characters").length} saved</span></div>
            {!rows("characters").length?<div className="empty-state"><span className="empty-icon"><Glyph name="characters"/></span><h3>No characters yet</h3><p>Create a character to keep visual notes together.</p></div>:
              <div className="character-grid">{rows("characters").map(a=><article className="character-card" key={a.id}>{a.portrait&&<img src={"/api/assets/"+a.portrait+"/preview"} alt={a.name+" portrait"}/>}<div><b>{a.name}</b><p>{a.bible}</p></div></article>)}</div>}
          </div>}

          {page==="Wallet"&&<div className="page-stack">
            <section className="wallet-overview">
              <div><span className="eyebrow light-eyebrow">AVAILABLE MOLA CREDITS</span><h2>{available} <small>credits</small></h2><p>{user.balance} total · {user.reserved} held for pending jobs</p></div>
              <span className="wallet-art"><Glyph name="wallet"/></span>
            </section>
            <Identity id={user.id}/>
            <CreditActivity items={rows("wallet_transactions")}/>
            {user.admin_free && <section className="content-card"><h2>Admin credit waiver</h2><p>Video generation and exports use 0 MOLA credits. WaveSpeed, KIE and fal still charge the connected provider accounts.</p></section>}
            <section className="content-card"><div className="section-heading"><span className="step-number"><Glyph name="wallet"/></span><div><h2>Add credits</h2><p>KBZPay and WavePay · USDT simulation only.</p></div></div>
              <p className="wallet-warning">Preview prices only. Do not send real money.</p>
              <table aria-label="MOLA credit packages" style={{width:"100%",borderCollapse:"collapse",fontVariantNumeric:"tabular-nums",fontSize:"clamp(13px, 3.5vw, 15px)"}}>
                <thead><tr>
                  <th scope="col" style={{textAlign:"left",paddingBlock:10}}>Credits</th>
                  <th scope="col" style={{textAlign:"right",paddingBlock:10}}>Kyats · MMK</th>
                  <th scope="col" style={{textAlign:"right",paddingBlock:10}}>Crypto · USDT</th>
                </tr></thead>
                <tbody>{creditPacks.map(n=><tr key={n} style={{borderTop:"1px solid #879b973d"}}>
                  <th scope="row" style={{textAlign:"left",paddingBlock:12,fontWeight:500}}>{n.toLocaleString("en-US")}</th>
                  <td style={{textAlign:"right",paddingBlock:12,fontWeight:700}}>{(n*pilotKyatsPerCredit).toLocaleString("en-US")} Ks</td>
                  <td style={{textAlign:"right",paddingBlock:12,fontWeight:700,color:"var(--accent-dark)"}}>{n/creditsPerUsdt} USDT</td>
                </tr>)}</tbody>
              </table>
              <p>For KBZPay help, contact @MOLA_Suppor_t on Telegram. Use sample receipts only.</p>
              <a className="telegram" aria-label="Contact @MOLA_Suppor_t on Telegram" href="https://t.me/MOLA_Suppor_t" target="_blank" rel="noopener noreferrer">Contact MOLA Support on Telegram <Glyph name="arrow"/></a>
              <p className="fine-print">Never share your KPay PIN, one-time code, MOLA password or recovery code.</p>
            </section>
            {user.role==="customer"&&<Topup request={api} refresh={refresh} packs={creditPacks}/>}
            {user.role==="admin"&&<PaymentSimulator/>}
            {rows("manual").length>0&&<section className="content-card"><h2>Manual transactions</h2>{rows("manual").map(a=><article key={a.id}>{new Date(a.created*1000).toLocaleString()} · {a.reference} · {a.amount_mmk} MMK · {a.delta} credits</article>)}</section>}
            <PaymentHistory items={rows("payments")}/>
          </div>}

          {page==="Settings"&&<div className="page-stack"><Identity id={user.id}/><section className="content-card"><div className="section-heading"><span className="step-number"><Glyph name="settings"/></span><div><h2>Account security</h2><p>Keep your recovery code up to date and stored safely.</p></div></div>
            <form onSubmit={submit("recovery")}><h3>Replace recovery code</h3><p>Creating a new code invalidates the old one immediately.</p><PasswordField label="Current password" busy={busy}/><button className="primary-button">Generate new code</button></form>
          </section></div>}

          {page==="History"&&<div className="page-stack"><div className="library-heading-row"><div><h2>Your exports</h2><p>Find and download your previous videos.</p></div><span className="count-pill">{rows("jobs").length} exports</span></div>
            {!rows("jobs").length?<div className="empty-state"><span className="empty-icon"><Glyph name="history"/></span><h3>No exports yet</h3><p>Your completed videos will appear here.</p><button className="text-action" onClick={()=>setPage("Studio")}>Create your first video <Glyph name="arrow"/></button></div>:
              <div className="history-list">{rows("jobs").map(j=><article className="history-card" key={j.id}><span className="history-icon"><Glyph name="film"/></span><div><b>{j.status==="complete"?"Video ready":j.status}</b><p>{new Date(j.created*1000).toLocaleString()}</p></div>{j.result&&<a className="download-button" href={"/api/assets/"+j.result}><Glyph name="download"/> Download MP4</a>}</article>)}</div>}
            {rows("prompts").length>0&&<section className="content-card"><h2>Saved notes</h2>{rows("prompts").map(a=><article key={a.id}>{a.body}</article>)}</section>}
          </div>}

          {page==="Review"&&user.role==="admin"&&<Review items={rows("admin")} request={api} refresh={refresh}/>}
          {page==="Admin"&&user.role==="admin"&&<div className="page-stack">
            <ProviderPanel request={api}/>
            <BillingReview request={api}/>
            <CreatorDirectory refresh={refresh}/>
            <button className="subtle-button" onClick={()=>refresh().catch(e=>setNote(String(e)))}>Refresh dashboard</button>
            <section className="content-card"><h2>Recent transactions</h2>{rows("manualLog").map(r=><article key={r.id}>{new Date(r.created*1000).toLocaleString()} · {r.email} · {r.reference} · {r.amount_mmk} MMK · {r.delta} credits</article>)}</section>
            <section className="content-card"><h2>Provider budget</h2>{!rows("budgets").length&&<p>No recorded requests.</p>}{rows("budgets").map(b=><article key={b.month}>{b.month} · spent ${(b.spent/100).toFixed(2)} · held ${(b.reserved/100).toFixed(2)} · {b.spent+b.reserved>=2000?"Blocked":b.spent+b.reserved>=1800?"Hold":b.spent+b.reserved>=1500?"Warning":b.spent+b.reserved>=1000?"Review":"Within budget"}</article>)}</section>
            <section className="content-card"><h2>Invoice review</h2><p>Match the request to the provider’s task history. Enter zero only for a verified no-charge result. An unknown task ID does not confirm a refund.</p>{!rows("unsettled").length&&<p>No outstanding reservations.</p>}{rows("unsettled").map(r=><form key={r.id} onSubmit={e=>{e.preventDefault();const cents=Number(new FormData(e.currentTarget).get("cents"));if(confirm("Verified the final invoice for "+r.id+" at "+cents+" cents? This permanently closes the hold."))void act("admin/reconcile/"+r.id,{cents,confirmed:true})}}><p>{r.month} · {r.status} · {r.estimate} cents held</p><p>Request {r.id} · Provider ID {r.external_id||"unknown"}</p>
              {r.status==="submitted"&&r.external_id&&r.job_status==="failed"&&<button type="button" className="subtle-button" onClick={()=>{
                if(confirm("Check the existing task once? A recovered video goes to the original owner. No new generation or wallet charge."))void act("admin/providers/recover/"+r.id)
              }}>Recover existing video</button>}
              {r.job_status?.endsWith("_recover")&&<p>Checking the existing result. Refresh dashboard for updates.</p>}
              {!r.external_id&&<p>Missing task ID. Verify provider history before settling or retrying.</p>}
              <label>Confirmed cost in US cents<input name="cents" type="number" min={0} max={1000000} step={1} required/></label><button className="primary-button">Record final amount</button></form>)}</section>
            <section className="content-card"><h2>Recent jobs</h2>{!rows("queue").length&&<p>No jobs.</p>}{rows("queue").map(j=><article key={j.id}>{j.id.slice(0,8)} · {j.status}</article>)}</section>
            <section className="content-card"><h2>Audit trail</h2>{!rows("audit").length&&<p>No events.</p>}{rows("audit").map(a=><article key={a.id}>{new Date(a.created*1000).toLocaleString()} · {a.action} · {a.actor.slice(0,8)} → {a.target.slice(0,8)}</article>)}</section>
          </div>}
        </fieldset>
      </section>
    </main>
  </div>
}
