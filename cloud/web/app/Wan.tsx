"use client"
import {useRef,useState, type FormEvent} from "react"

type Row = {id:string,name:string,payload?:string,status:string,result:string,progress?:number}
type Props = {
  kie:boolean, wave:boolean, projects:Row[], images:Row[], jobs:Row[],
  available:number, free:boolean, send:(v:object)=>Promise<boolean>
}

export default function Wan({kie,wave,projects,images,jobs,available,free,send}:Props){
  const [model,setModel]=useState(kie?"wan26":"wan22")
  const [mode,setMode]=useState("image")
  const [image,setImage]=useState("")
  const [res,setRes]=useState("720p")
  const [secs,setSecs]=useState(5)
  const [audio,setAudio]=useState(true)
  const [prompt,setPrompt]=useState("")
  const request=useRef({body:"",key:""})
  const eco=model==="wan22"
  const enabled=eco?wave:kie
  const needsImage=eco||mode==="image"
  const amount=free?0:eco?1:secs/5*(needsImage?(res==="720p"?(audio?4:2):(audio?6:3)):(res==="720p"?7:11))
  const units=secs/5*(needsImage?(res==="720p"?(audio?40:20):(audio?60:30)):(res==="720p"?70:105))
  const price=eco?"$0.05 on WaveSpeed":units+" KIE credits"
  const wallet=amount+" MOLA credit"+(amount===1?"":"s")
  const active=jobs.find(j=>/^(kie|wave)_/.test(j.status))
  const latest=active||jobs.find(j=>j.payload?.includes('"credits"'))
  const short=available<amount
  const disabled=!enabled||!!active||short||!projects.length||prompt.trim().length<2||(needsImage&&!image)

  async function generate(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    if(disabled)return
    const project=new FormData(e.currentTarget).get("project")
    const fields={project,prompt:prompt.trim(),image:needsImage?image:null}
    const payload=eco?{...fields,model:"wan22"}:{...fields,seconds:secs,resolution:res,audio:!needsImage||audio}
    const body=JSON.stringify(payload)
    const provider=eco?"WaveSpeed":"KIE"
    if(!confirm("Send your "+(needsImage?"image and ":"")+"prompt to "+provider+"? Estimated cost is "+price+" and "+wallet+"."))return
    if(request.current.body!==body)request.current={body,key:crypto.randomUUID()}
    if(await send({...payload,key:request.current.key}))request.current={body:"",key:""}
  }

  return <section className="content-card">
    <div className="section-heading"><span className="step-number">AI</span><div>
      <h2>Wan video generation</h2>
      <p>{free?"Admin Free Generation Mode · Provider charges still apply.":"Admin-only video generation"}</p>
    </div></div>
    <form className="storyboard-form" onSubmit={generate}>
      <div className="form-grid">
        <label>Model<select value={model} onChange={e=>setModel(e.target.value)}>
          <option value="wan26" disabled={!kie}>Wan 2.6 · KIE{!kie?" (disabled)":""}</option>
          <option value="wan22" disabled={!wave}>Wan 2.2 5B · WaveSpeed{!wave?" (disabled)":""}</option>
        </select></label>
        <label>Project<select name="project" required>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {eco?<p>Image to video · 720p<br/>WaveSpeed sets the clip length. No audio controls.</p>:
          <label>Generation mode<select value={mode} onChange={e=>setMode(e.target.value)}>
            <option value="image">Image + prompt → video</option><option value="text">Text → video</option>
          </select></label>}
        {needsImage&&<label>Source image<select required value={image} onChange={e=>setImage(e.target.value)}>
          <option value="">Select Library image</option>
          {images.map(i=><option key={i.id} value={i.id}>Image {i.id.slice(0,8)}</option>)}
        </select></label>}
        {!eco&&<>
          <label>Resolution<select value={res} onChange={e=>setRes(e.target.value)}><option>720p</option><option>1080p</option></select></label>
          <label>Duration<select value={secs} onChange={e=>setSecs(Number(e.target.value))}>{[5,10,15].map(n=><option key={n} value={n}>{n} seconds</option>)}</select></label>
          <label>Audio<select disabled={!needsImage} value={!needsImage||audio?"on":"off"} onChange={e=>setAudio(e.target.value==="on")}><option value="on">Native audio</option><option value="off">Silent</option></select></label>
        </>}
      </div>
      {needsImage&&image&&<img src={"/api/assets/"+image+"/preview"} alt="Selected source" style={{maxWidth:"100%",maxHeight:180,borderRadius:12}}/>}
      <label>Prompt<textarea required minLength={2} maxLength={1500} rows={3} value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="Describe the motion and camera movement…"/></label>
      <p>Estimated cost · {price} · {wallet}</p>
      <button className="primary-button" disabled={disabled}>{active?"Generation in progress":short?"Insufficient MOLA balance":"Generate video · "+wallet}</button>
      {latest&&<p role="status">{latest.status.replace(/^(wave|kie)_/,"")}
        {active&&" · "+(active.progress||0)+"%"}
        {latest.result&&<a href={"/api/assets/"+latest.result}> Download MP4</a>}
      </p>}
    </form>
  </section>
}
