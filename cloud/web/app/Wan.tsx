"use client"
import {pausedReason} from "./wanStatus"
import {useRef,useState, type FormEvent} from "react"

type Row = {lease?:number,failure?:string,review?:boolean,id:string,name:string,payload?:string,status:string,result:string,progress?:number,created:number}
type Props = {
  visible:boolean, kie:boolean, wave:boolean, projects:Row[], images:Row[], jobs:Row[], available:number, free:boolean,
  request:(path:string,data:object)=>Promise<string>, library:()=>void
}
const PROMPT_LIMIT=3000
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
  return ({queued:"Queued",sending:"Submitting",waiting:"Processing",complete:job.result?"Ready":"Expired",failed:"Failed"} as Record<string,string>)[suffix]||suffix
}
export default function Wan({visible,kie,wave,projects,images,jobs,available,free,request,library}:Props){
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
  const promptBox=useRef<HTMLTextAreaElement>(null)
  const count=Array.from(prompt).length
  const tooLong=count>PROMPT_LIMIT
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
  const blocked=!enabled?"Provider disabled":active?"Generation in progress":!chosen||creating?"Choose a project":needsImage&&!source?"Choose a source image":tooLong?"Shorten your prompt":Array.from(prompt.trim()).length<2?"Add a prompt":available<amount?"Insufficient MOLA credits":""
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
      if(path==="admin/wan"){setSelected(id);repeat.current={body:"",key:""}}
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
    void submit("admin/wan",{...payload,key:repeat.current.key})
  }
  return <div className="director">
    <section className="deck" aria-label="Generation controls">
      <div className="lineup"><h2>New generation</h2><span className={enabled?"live":"paused"}>{enabled?"Enabled":"Preview only"}</span></div>
      {!projects.length||creating?<form className="new-film" onSubmit={e=>{e.preventDefault();if(name.trim())void submit("projects",{name:name.trim()})}}>
        <label>New project<input maxLength={100} required value={name} onChange={e=>setName(e.target.value)} placeholder="Project name"/></label>
        <button className="small-cta" disabled={!name.trim()||pending}>Create</button>
        {!!projects.length&&<button type="button" className="plain" onClick={()=>setCreating(false)}>Cancel</button>}
      </form>:<div className="new-film"><label>Project<select value={chosen?.id} onChange={e=>setProject(e.target.value)}>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <button className="small-cta" onClick={()=>setCreating(true)}>+ New</button></div>}
      <form onSubmit={generate}>
        <div className="pair" aria-label="Video model">{[false,true].map(v=><button key={String(v)} type="button" aria-pressed={eco===v} onClick={()=>setEco(v)}>
          <b>{v?"Wan 2.2 5B":"Wan 2.6"}</b><small>{v?"WaveSpeed":"KIE"}{!(v?wave:kie)?" · Off":""}</small>
        </button>)}</div>
        <div className="switches">
          <button type="button" aria-pressed={needsImage} onClick={()=>setText(false)}>Image to video</button>
          <button type="button" aria-pressed={!needsImage} disabled={eco} onClick={()=>setText(true)}>Text to video</button>
        </div>
        {needsImage&&source&&<div className="lineup">
          <span>Source image</span>
          <button className="plain" type="button" disabled={pending} onClick={()=>{
            setImage("");setSelected("draft");setError("")
          }}>Remove photo</button>
        </div>}
        {needsImage&&<div className="source-line">
          <label className="attach">{source?<><img alt="Source" src={"/api/assets/"+image+"/preview"}/><span className="replace-label">Replace</span></>:"+ Upload image"}
            <input aria-label={source?"Replace photo":"Upload source image"} type="file" accept="image/jpeg,image/png" disabled={pending} onChange={e=>{
              const file=e.target.files?.[0];e.target.value=""
              if(!file)return
              if(file.size>5000000||!["image/jpeg","image/png"].includes(file.type)){setError("Use a JPG or PNG up to 5 MB.");return}
              const data=new FormData();data.set("file",file);void submit("assets",data)
            }}/>
          </label>
          <select aria-label="Library image" value={source?.id||""} onChange={e=>{setImage(e.target.value);setSelected("draft")}}>
            <option value="">{images.length?"Choose from Library":"JPG or PNG · 5 MB"}</option>
            {images.map(i=><option key={i.id} value={i.id}>Image {i.id.slice(0,8)}</option>)}
          </select>
        </div>}
        <div>
          <div className="lineup">
            <label htmlFor="wan-prompt">Prompt</label>
            <div className="prompt-tools">
              <small id="prompt-count">{count} / {PROMPT_LIMIT}</small>
              <button className="plain" type="button" disabled={!prompt||pending} onClick={()=>{
                setPrompt("");setError("");promptBox.current?.focus()
              }}>Clear prompt</button>
            </div>
          </div>
          <textarea id="wan-prompt" ref={promptBox} required minLength={2} rows={4}
            aria-describedby="prompt-count" aria-invalid={tooLong}
            value={prompt} onChange={e=>setPrompt(e.target.value)}
            placeholder="Describe your scene, movement and light…"/>
          {tooLong&&<p role="alert">Remove {count-PROMPT_LIMIT} characters to fit the 3000 character limit.</p>}
        </div>
        <div className="suggestions">{suggestions.map(([title,copy])=>{
          const next=(prompt.trim()+" "+copy).trim()
          return <button type="button" key={title} disabled={Array.from(next).length>PROMPT_LIMIT}
            onClick={()=>setPrompt(next)}>+ {title}</button>
        })}</div>
        {eco?<p>720p image animation. WaveSpeed sets the duration and audio.</p>:<div className="choices">
          <label>Resolution<select value={res} onChange={e=>setRes(e.target.value)}><option>720p</option><option>1080p</option></select></label>
          <label>Duration<select value={secs} onChange={e=>setSecs(Number(e.target.value))}>{[5,10,15].map(n=><option key={n} value={n}>{n} sec</option>)}</select></label>
          <label>Audio<select disabled={!needsImage} value={!needsImage||audio?"on":"off"} onChange={e=>setAudio(e.target.value==="on")}><option value="on">On</option><option value="off">Off</option></select></label>
        </div>}
        <div className="lineup estimate"><span>Estimate</span><b>{price} · {amount} MOLA</b></div>
        {error&&<p role="alert">{error}</p>}
        <button className="primary-button" disabled={pending||!!blocked}>{pending?"Saving…":blocked||"Review generation →"}</button>
        {!enabled&&<div className="worker-help">
          <b>{provider} is off</b>
          <p>Copy your prompt before restarting. In the Codespaces cloud folder, run</p>
          <code>bash video-studio.sh live {eco?"wavespeed":"kie"}</code>
          <p>Type ENABLE to start paid processing. Queued jobs may incur charges.</p>
        </div>}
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
              {shown.failure&&spec.credits>0&&" MOLA hold released."}
              {shown.review&&" Check Admin → Invoice review."}</p>:shown.status==="complete"?<p>This file is no longer available.</p>:<>
            <progress value={shown.progress||0} max="100"/><span>{shown.progress||0}% · Job progress</span></>}</div>:
          needsImage&&source?<img alt="Source frame" src={"/api/assets/"+source.id+"/preview"}/>:<span className="sample">Concept art</span>}
        </div>
        <div className="lineup details"><span>{shown?(spec.model==="wan22"?"Wan 2.2 5B · 720p":"Wan 2.6 · "+spec.resolution+" · "+spec.seconds+"s"):format}</span>
          {shown?.result?<a href={"/api/assets/"+shown.result}>Download MP4 ↓</a>:<button className="plain" onClick={library}>Open Library ↗</button>}</div>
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
      <b>Estimated charge · {price} + {amount} MOLA</b>
      <p>Provider charges apply even when your MOLA fee is waived.</p>
      <div className="lineup"><button className="plain" type="button" onClick={()=>dialog.current?.close()}>Cancel</button><button className="primary-button" disabled={pending||!!blocked||review!==signature} onClick={confirmJob}>Generate video</button></div>
    </dialog>
  </div>
}
