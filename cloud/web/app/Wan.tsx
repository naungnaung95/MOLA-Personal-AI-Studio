"use client"
import {useRef,useState} from "react"
type Row={id:string,name:string,payload?:string,status:string,result:string}
export default function Wan({projects,images,jobs,available,free,send}:{projects:Row[],images:Row[],jobs:Row[],available:number,free:boolean,send:(v:object)=>Promise<boolean>}){
 const [mode,setMode]=useState("image"),[image,setImage]=useState(""),[res,setRes]=useState("720p"),[secs,setSecs]=useState(5),[audio,setAudio]=useState(true),[prompt,setPrompt]=useState("")
 const key=useRef("")
 const amount=free?0:secs/5*(mode==="image"?(res==="720p"?(audio?4:2):(audio?6:3)):(res==="720p"?7:11))
 const provider=secs/5*(mode==="image"?(res==="720p"?(audio?40:20):(audio?60:30)):(res==="720p"?70:105))
 const latest=jobs.find(j=>j.payload?.includes('"credits"'))
 const active=jobs.some(j=>j.status.startsWith("kie_"))
 return <section className="content-card"><div className="section-heading"><span className="step-number">AI</span><div><h2>Wan 2.6 video generation</h2><p>{free?"Admin Free Generation Mode · KIE still charges for generation.":"Admin-only pilot · Kie.ai"}</p></div></div>
 <form className="storyboard-form" onSubmit={async e=>{e.preventDefault();if(active||!confirm("Generate for "+amount+" MOLA credits? Estimated provider use: "+provider+" Kie credits."))return;if(!key.current)key.current=crypto.randomUUID();const ok=await send({key:key.current,project:(new FormData(e.currentTarget)).get("project"),image:mode==="image"?image:null,prompt,seconds:secs,resolution:res,audio:mode==="text"||audio});if(ok)key.current=""}}>
 <div className="form-grid"><label>Project<select name="project" required>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><label>Generation mode<select value={mode} onChange={e=>setMode(e.target.value)}><option value="image">Image + prompt → video</option><option value="text">Text → video</option></select></label>
 {mode==="image"&&<label>Source image<select required value={image} onChange={e=>setImage(e.target.value)}><option value="">Select Library image</option>{images.map(i=><option key={i.id} value={i.id}>Image {i.id.slice(0,8)}</option>)}</select></label>}
 <label>Resolution<select value={res} onChange={e=>setRes(e.target.value)}><option>720p</option><option>1080p</option></select></label><label>Duration<select value={secs} onChange={e=>setSecs(Number(e.target.value))}>{[5,10,15].map(n=><option key={n}>{n}</option>)}</select></label></div>
 <label>Prompt<textarea required minLength={2} maxLength={1500} rows={3} value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="Describe motion, camera movement and sound…"/></label>
 <label>Audio<select disabled={mode==="text"} value={mode==="text"||audio?"on":"off"} onChange={e=>setAudio(e.target.value==="on")}><option value="on">Native audio</option><option value="off">Silent</option></select></label>
 <p>Estimated provider use: {provider} Kie credits · MOLA price: {amount} credits</p>
 <button className="primary-button" disabled={active||(!free&&available<amount)||!projects.length||!prompt.trim()||mode==="image"&&!image}>{active?"Generation in progress":!free&&available<amount?"Insufficient MOLA balance":"Generate · "+amount+" MOLA credits"}</button>
 {latest&&<p role="status">{latest.status}{latest.result&&<a href={"/api/assets/"+latest.result}> Download MP4</a>}</p>}
 </form></section>
}
