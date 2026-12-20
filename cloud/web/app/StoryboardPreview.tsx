"use client"
import {useEffect,useState} from "react"

type Scene = {id:string,seconds:number,caption:string}
const time = (s:number) => [Math.floor(s/60), Math.floor(s%60)].map(v=>String(v).padStart(2,"0")).join(":")

function Lake(){
  return <svg className="lake" aria-hidden="true" viewBox="0 0 800 450" preserveAspectRatio="xMidYMid slice">
    <defs>
      <linearGradient id="dusk" x2="0" y2="1">
        <stop stopColor="#112b3d"/><stop offset=".62" stopColor="#397477"/><stop offset="1" stopColor="#efbb83"/>
      </linearGradient>
      <linearGradient id="inlet" x2="0" y2="1">
        <stop stopColor="#387678"/><stop offset="1" stopColor="#0b222d"/>
      </linearGradient>
    </defs>
    <path fill="url(#dusk)" d="M0 0H800V340H0Z"/>
    <defs><radialGradient id="sunlight"><stop stopColor="#ffdfa3" stopOpacity=".44"/><stop offset="1" stopColor="#ffdfa3" stopOpacity="0"/></radialGradient></defs>
    <circle cx="604" cy="236" r="165" fill="url(#sunlight)"/>
    <path d="M378 146l98-8 164 8-84 4zM650 104l150-19v11z" opacity=".23" fill="#ffedc6"/>
    <circle cx="604" cy="236" r="45" fill="#ffe1aa"/>
    <path fill="#497777" d="M0 240L135 170 270 260 350 230 510 295 635 248 706 265 800 219V350H0Z"/>
    <path fill="#21535a" d="M0 164L91 209 120 205 225 275 304 286 426 323 565 305 696 273 800 212V342H0Z"/>
    <path fill="url(#inlet)" d="M0 325H800V450H0Z"/>
    <path stroke="#ffd9a3" strokeWidth="3" opacity=".65" d="M564 331h79m-64 7h39m-45 8h60m-51 10h26m-14 12h23m-29 13h14"/>
    <path fill="#102d38" d="M0 235L84 268 153 319 309 344 0 351ZM800 267L722 312 662 325 800 329Z"/>
    <path stroke="#b9d0c2" strokeWidth="2" opacity=".4" d="M200 371h90m-23 6h47m48-19h75m-10 11h26m27 30h66m-37 10h63m64-36h24"/>
    <path fill="#0a202b" d="M0 336L78 351 189 393 370 450H0ZM800 340L700 390 563 450H800Z"/>
    <path stroke="#102d38" fill="none" strokeWidth="2.5" d="M650 146q10 0 16 8q5-9 18-10m-62 23q7 0 11 6q4-7 12-7"/>
  </svg>
}

export default function StoryboardPreview({scenes,ai,ratio,onUpload}:{scenes:Scene[],ai:boolean,ratio:string,onUpload:()=>void}){
  const [cursor,setCursor]=useState(0)
  const [playing,setPlaying]=useState(false)
  const durations=scenes.map(scene=>ai?5:scene.seconds)
  const total=durations.reduce((a,b)=>a+b,0)
  const at=Math.min(total,cursor)
  const starts=durations.map((_,i)=>durations.slice(0,i).reduce((a,b)=>a+b,0))
  const index=starts.reduce((active,start,i)=>start<=at?i:active,0)
  const scene=scenes[index]
  useEffect(()=>{
    if(!playing)return
    if(cursor>=total){setPlaying(false);return}
    const timer=window.setTimeout(()=>setCursor(t=>Math.min(t+0.25,total)),250)
    return ()=>window.clearTimeout(timer)
  },[playing,cursor,total])
  function seek(t:number){ setPlaying(false);setCursor(t) }
  return <section className="content-card monitor" aria-label="Storyboard preview">
    <div className="studio-line"><h2>Storyboard preview</h2>{scene&&<span className="scene-position">Scene {index+1} of {scenes.length}</span>}<span className="format-tag">{ratio} · 720p</span></div>
    <div className="monitor-stage">
      {scene?<div className={"monitor-frame"+(ratio==="9:16"?" vertical":"")}>
        <img src={"/api/assets/"+scene.id+"/preview"} alt={"Preview of scene "+(index+1)}/>
        {scene.caption&&<span className="monitor-caption">{scene.caption}</span>}
      </div>:<>
        <Lake/>
        <div className="monitor-hint"><b>Start with a photo</b><span>Choose a Library image below or add a new one.</span>
          <button type="button" className="start-photo" onClick={onUpload}>+ Add first photo</button></div>
      </>}
    </div>
    <div className="transport">
      <button type="button" className="transport-toggle" aria-label={playing?"Pause preview":"Play preview"}
        disabled={!total} onClick={()=>{if(at===total)setCursor(0);setPlaying(!playing)}}>
        <svg viewBox="0 0 20 20" width="18" height="18" fill="currentColor" aria-hidden="true">
          <path d={playing?"M4 3h4v14H4z M12 3h4v14h-4z":"M5 2l13 8-13 8z"}/>
        </svg>
      </button>
      <span>{time(at)}</span>
      <input type="range" aria-label="Preview position" min={0} max={total||1} step={0.25} disabled={!total}
        value={at} onChange={e=>seek(Number(e.target.value))}/>
      <span>{time(total)}</span>
    </div>
    {scene&&<>
      <div className="preview-strip" aria-label="Jump to scene">
        {scenes.map((s,i)=><button type="button" className="preview-cut" key={i} onClick={()=>seek(starts[i])}
          aria-label={"Preview scene "+(i+1)} aria-current={i===index?"true":undefined}>
          <img alt="" src={"/api/assets/"+s.id+"/preview"}/><span>{i+1} · {durations[i]}s</span>
        </button>)}
      </div>
      <p className="fine-print">Silent timing preview. Motion and audio are added during export.</p>
    </>}
  </section>
}
