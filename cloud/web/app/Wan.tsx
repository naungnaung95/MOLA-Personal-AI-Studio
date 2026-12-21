"use client"
import {pausedReason} from "./wanStatus"
import {useRef,useState, type FormEvent} from "react"

type Row = {released?:boolean,lease?:number,failure?:string,review?:boolean,id:string,name:string,payload?:string,status:string,result:string,progress?:number,created:number}
type Props = {
  admin:boolean, deleteSession:(id:string)=>Promise<boolean>, visible:boolean, kie:boolean, wave:boolean, projects:Row[], images:Row[], jobs:Row[], available:number, free:boolean,
  request:(path:string,data:object)=>Promise<string>, library:()=>void
}
const suggestions=[
  ["Slow push","Slowly push in toward the subject. Keep the subject sharp as the background softens."],
  ["Orbit","Glide around the subject in a gentle arc, with natural foreground parallax."],
  ["Wide reveal","Pull back to reveal the full landscape. Warm light drifts across the frame."]
]
function read(job:Row){
  try {return JSON.parse(job.payload||"{}")||{}} catch{return {}}
}
function stage(job:Row,kie:boolean,wave:boolean){
  if(job.review)return "Invoice review needed"
  const suffix=job.status.replace(/^(wave|kie)_/,"")
  const paused=pausedReason(job,kie,wave)
  if(paused)return paused
  return ({recover:"Checking saved result",queued:"Queued",sending:"Submitting",waiting:"Processing",complete:job.result?"Ready":"Expired",failed:"Failed"} as Record<string,string>)[suffix]||suffix
}
export default function Wan({admin,deleteSession,visible,kie,wave,projects,images,jobs,available,free,request,library}:Props){
  const [eco,setEco]=useState(!kie&&wave)
  const [text,setText]=useState(false)
  const [image,setImage]=useState("")
  const [project,setProject]=useState("")
  const [creating,setCreating]=useState(false)
  const [name,setName]=useState("")
  const [res,setRes]=useState("720p")
  const [secs,setSecs]=useState(5)
  const [audio,setAudio]=useState(true)
  const [prompt,setPrompt]=useState("")
  const [error,setError]=useState("")
  const [selected,setSelected]=useState("")
  const [pending,setPending]=useState(false)
  const [review,setReview]=useState("")
  const dialog=useRef<HTMLDialogElement>(null)
  const repeat=useRef({body:"",key:""})
  const enabled=eco?wave:kie, needsImage=eco||!text
  const source=images.find(i=>i.id===image)
  const chosen=projects.find(p=>p.id===project)||projects[0]
  const amount=free?0:eco?1:secs/5*(needsImage?(res==="720p"?(audio?4:2):(audio?6:3)):(res==="720p"?7:11))
  const units=secs/5*(needsImage?(res==="720p"?(audio?40:20):(audio?60:30)):(res==="720p"?70:105))
  const price=eco?"US$0.05":units+" KIE credits"
  const provider=eco?"WaveSpeed":"KIE"
  const format=eco?"720p · Fixed clip":res+" · "+secs+"s · "+(!needsImage||audio?"Audio":"Silent")
  const history=jobs.filter(j=>read(j).credits!==undefined)
  const active=history.find(j=>/^(kie|wave)_/.test(j.status))
  const shown=history.find(j=>j.id===selected)||(selected==="draft"?undefined:active||history[0])
  const spec=shown&&read(shown)
  const blocked=!enabled?"Provider disabled":active?"Generation in progress":!chosen||creating?"Choose a project":needsImage&&!source?"Choose a source image":prompt.trim().length<2?"Add a prompt":available<amount?"Insufficient MOLA credits":""
  const fields={project:chosen?.id,prompt:prompt.trim(),image:needsImage?source?.id:null}
  const payload=eco?{...fields,model:"wan22"}:{...fields,seconds:secs,resolution:res,audio:!needsImage||audio}
  const body=JSON.stringify(payload)
  const signature=JSON.stringify([body,amount,price])
  async function submit(path:string,data:object){
    if(pending)return
    setPending(true);setError("")
    try{
      const id=await request(path,data)
      if(path==="projects"){setProject(id);setCreating(false);setName("")}
      if(path==="assets"){setImage(id);setSelected("draft")}
      if(path==="admin/wan"||path==="wan"){setSelected(id);repeat.current={body:"",key:""}}
    }catch(e){setError(e instanceof Error?e.message:"Unable to save. Check your connection.")}
    finally{setPending(false)}
  }
  function generate(e:FormEvent){
    e.preventDefault()
    if(blocked||pending)return
    setReview(signature);dialog.current?.showModal()
  }
  function confirmJob(){
    dialog.current?.close()
    if(review!==signature||blocked||pending){setError("Settings changed. Review the estimate again.");return}
    if(repeat.current.body!==body)repeat.current={body,key:crypto.randomUUID()}
    void submit(admin?"admin/wan":"wan",{...payload,key:repeat.current.key})
  }
  if(!visible)return null
  return <div className="director">
    <section className="deck" aria-label="Generation controls">
      <div className="lineup"><h2>New generation</h2><span className={enabled?"live":"paused"}>{enabled?"Enabled":"Preview only"}</span></div>
      {!projects.length||creating?<form className="new-film" onSubmit={e=>{e.preventDefault();if(name.trim())void submit("projects",{name:name.trim()})}}>
        <label>New project<input maxLength={100} required value={name} onChange={e=>setName(e.target.value)} placeholder="Project name"/></label>
        <button className="small-cta" disabled={!name.trim()||pending}>Create</button>
        {!!projects.length&&<button type="button" className="plain" onClick={()=>setCreating(false)}>Cancel</button>}
      </form>:<div className="new-film"><label>Project<select value={chosen?.id} onChange={e=>setProject(e.target.value)}>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <button className="small-cta" onClick={()=>setCreating(true)}>+ New</button></div>}
      {chosen&&!creating&&<button type="button" disabled={pending} className="delete-asset" onClick={async()=>{
        if(await deleteSession(chosen.id)){setProject("");setImage("");setPrompt("");setSelected("draft");setError("")}
      }}>Delete session</button>}
      <form onSubmit={generate}>
        <div className="pair" aria-label="Video model">{[false,true].map(v=><button key={String(v)} type="button" aria-pressed={eco===v} onClick={()=>setEco(v)}>
          <b>{v?"Wan 2.2 5B":"Wan 2.6"}</b><small>{v?"WaveSpeed":"KIE"}{!(v?wave:kie)?" · Off":""}</small>
        </button>)}</div>
        <div className="switches">
          <button type="button" aria-pressed={needsImage} onClick={()=>setText(false)}>Image to video</button>
          <button type="button" aria-pressed={!needsImage} disabled={eco} onClick={()=>setText(true)}>Text to video</button>
        </div>
        {needsImage&&<section className="source-photos">
          <div className="lineup"><b>Source photo</b>
            {source&&<button type="button" className="plain" onClick={()=>{setImage("");setSelected("draft")}}>Remove photo</button>}
          </div>
          <div className="source-line">
          <label className="attach">{source?<img alt="Source" src={"/api/assets/"+image+"/preview"}/>:"+ Add photo"}
            <input aria-label="Upload source image" type="file" accept="image/jpeg,image/png" disabled={pending} onChange={e=>{
              const file=e.target.files?.[0];e.target.value=""
              if(!file)return
              if(file.size>5000000||!["image/jpeg","image/png"].includes(file.type)){setError("Use a JPG or PNG up to 5 MB.");return}
              const data=new FormData();data.set("file",file);void submit("assets",data)
            }}/>
          </label>
          <select aria-label="Library image" value={source?.id||""} onChange={e=>{setImage(e.target.value);setSelected("draft")}}>
            <option value="">{images.length?"Saved photos":"JPG or PNG · 5 MB"}</option>
            {images.map(i=><option key={i.id} value={i.id}>Image {i.id.slice(0,8)}</option>)}
          </select>
          </div>
          <small>{source?"Click the image to replace it.":"Upload directly from your device."} JPG or PNG · 5 MB max</small>
        </section>}
        <label><span className="lineup">Prompt<small>{prompt.length} / 3000</small></span>
          <textarea required minLength={2} maxLength={3000} rows={3} value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="Describe your scene, movement and light…"/>
        </label>
        <div className="suggestions">{suggestions.map(([title,copy])=><button type="button" key={title} onClick={()=>setPrompt(p=>(p.trim()+" "+copy).trim().slice(0,3000))}>+ {title}</button>)}</div>
        {eco?<p>720p image animation. WaveSpeed sets the duration and audio.</p>:<div className="choices">
          <label>Resolution<select value={res} onChange={e=>setRes(e.target.value)}><option>720p</option><option>1080p</option></select></label>
          <label>Duration<select value={secs} onChange={e=>setSecs(Number(e.target.value))}>{[5,10,15].map(n=><option key={n} value={n}>{n} sec</option>)}</select></label>
          <label>Audio<select disabled={!needsImage} value={!needsImage||audio?"on":"off"} onChange={e=>setAudio(e.target.value==="on")}><option value="on">On</option><option value="off">Off</option></select></label>
        </div>}
        <div className="lineup estimate"><span>Estimate</span><b>{admin?price+" · ":""}{amount} MOLA</b></div>
        {error&&<p role="alert">{error}</p>}
        <button className="primary-button" disabled={pending||!!blocked}>{pending?"Saving…":blocked||"Review generation →"}</button>
        {!enabled&&<p>{admin?"Start the "+provider+" worker to enable paid generation.":"Generation is offline. You can still prepare a photo and prompt."}</p>}
      </form>
    </section>
    <div className="screen-column">
      <section className="deck monitor">
        <div className="lineup"><h2>{shown?"Video preview":needsImage&&source?"Source preview":"Preview"}</h2>
          {shown&&<button className="plain" onClick={()=>setSelected("draft")}>Show draft</button>}</div>
        <div className="frame">
          {shown?.result?visible?<video key={shown.result} controls playsInline preload="metadata" src={"/api/assets/"+shown.result+"/preview"}/>:null:
          shown?<div className="job-display" role="status"><b>{stage(shown,kie,wave)}</b>
            {pausedReason(shown,kie,wave)?<p>Check provider history before retrying. This view does not submit another request.</p>:shown.status==="failed"?<p>{shown.failure||"Check provider history before submitting again."}
              {spec.credits>0&&(shown.released?" MOLA hold released.":" Check your wallet or contact support before retrying.")}
              {shown.review&&" Check Admin → Invoice review."}</p>:shown.status==="complete"?<p>This file is no longer available.</p>:<>
            <progress value={shown.progress||0} max="100"/><span>{shown.progress||0}% · Job progress</span></>}</div>:
          needsImage&&source?<img alt="Source frame" src={"/api/assets/"+source.id+"/preview"}/>:<span className="sample">Concept art</span>}
        </div>
        <div className="lineup details"><span>{shown?(spec.model==="wan22"?"Wan 2.2 5B · 720p":"Wan 2.6 · "+spec.resolution+" · "+spec.seconds+"s"):format}</span>
          {shown?.result?<a href={"/api/assets/"+shown.result}>Download MP4 ↓</a>:<button className="plain" onClick={library}>Open Profile ↗</button>}</div>
      </section>
      <section className="deck recent">
        <div className="lineup"><h2>Recent generations</h2><small>Latest {Math.min(history.length,5)}</small></div>
        {!history.length?<p>Your first video will appear here. Select a project and add a prompt to get started.</p>:history.slice(0,5).map(job=><button className="take" aria-pressed={shown?.id===job.id} key={job.id} onClick={()=>setSelected(job.id)}>
          <span><b>{read(job).prompt}</b><small>{read(job).model==="wan22"?"WaveSpeed":"KIE"} · {new Date(job.created*1000).toLocaleString()}</small></span><strong>{stage(job,kie,wave)}</strong>
        </button>)}
      </section>
    </div>
    <dialog className="deck approval" ref={dialog} aria-labelledby="review-heading">
      <h2 id="review-heading">Confirm paid generation</h2>
      <p>{chosen?.name} · {eco?"Wan 2.2 5B":"Wan 2.6"} · {format}</p>
      <p>Your {needsImage?"image and prompt":"prompt"} will be sent to {provider}. Only submit content you have permission to share.</p>
      <b>Estimated charge · {admin?price+" + ":""}{amount} MOLA</b>
      {admin&&<p>Provider charges apply even when your MOLA fee is waived.</p>}
      <div className="lineup"><button className="plain" type="button" onClick={()=>dialog.current?.close()}>Cancel</button><button className="primary-button" disabled={pending||!!blocked||review!==signature} onClick={confirmJob}>Generate video</button></div>
    </dialog>
  </div>
}
