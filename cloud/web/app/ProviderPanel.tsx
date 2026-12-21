"use client"
import {useEffect,useState} from "react"
import "./providers.css"

type Card={
  id:"kie"|"wave"|"customers",configured:boolean,paused:boolean,version:string|null,
  online?:boolean,queued?:number,status?:string,checked?:number,balance?:number,clips?:number
}
type Summary={cards:Card[],today:number,monthly:number,held:number,invoices:number}
type Props={request:(path:string,data?:object)=>Promise<any>}
const names={kie:"KIE · Wan 2.6",wave:"WaveSpeed · Wan 2.2",customers:"Customer generation"}
const route="admin/providers"
const dollars=(cents:number)=>"$"+(cents/100).toFixed(2)

export default function ProviderPanel({request}:Props){
  const [data,setData]=useState<Summary>()
  const [busy,setBusy]=useState(false)
  const [notice,setNotice]=useState("")
  const [watch,setWatch]=useState<Record<string,number>>({})
  const checking=Object.keys(watch).length>0
  useEffect(()=>{
    let live=true
    let timer:number
    const start=Date.now()
    async function read(){
      try{
        const next:Summary=await request(route)
        if(!live)return
        setData(next)
        const pending=next.cards.some(c=>c.id in watch && (c.checked||0)<=watch[c.id])
        if(checking&&(!pending||Date.now()-start>75000)){
          setNotice(pending?"Some checks timed out. Check the worker and try again.":"Balance check finished.")
          setWatch({})
          return
        }
      }catch{
        if(!live)return
        setNotice("Could not refresh provider status. Check the API connection.")
        if(checking){setWatch({});return}
      }
      timer=window.setTimeout(read,checking?2500:20000)
    }
    if(!busy)void read()
    return ()=>{live=false;window.clearTimeout(timer)}
  },[busy,watch,checking,request])
  async function refresh(){
    if(!data||busy||checking)return
    setBusy(true);setNotice("")
    try{
      const {requested}:{requested:string[]}=await request(route+"/check",{})
      if(!requested.length)setNotice("No new check started. Check worker status or wait 10 seconds.")
      else setWatch(Object.fromEntries(data.cards.filter(c=>requested.includes(c.id)).map(c=>[c.id,c.checked||0])))
    }catch{setNotice("Unable to start balance check.")}
    finally{setBusy(false)}
  }
  async function toggle(c:Card){
    if(busy||!confirm((c.paused?"Resume "+names[c.id]+"? Eligible users can submit paid jobs.":"Pause "+names[c.id]+"? Unsent jobs may be cancelled. Submitted jobs continue.")))return
    setBusy(true);setNotice("")
    try{
      setData(await request(route+"/switch/"+c.id,{version:c.version,paused:!c.paused,confirmed:true}))
      setNotice(names[c.id]+(c.paused?" resumed.":" paused."))
    }catch{setNotice("Change not confirmed. Check the refreshed status before trying again.")}
    finally{setBusy(false)}
  }
  function control(c:Card){
    return <button type="button" className="subtle-button" disabled={busy||!c.configured}
      aria-label={(c.paused?"Resume ":"Pause ")+names[c.id]} onClick={()=>void toggle(c)}>
      {!c.configured?"Disabled in deployment":c.paused?"Resume":"Pause"}
    </button>
  }
  return <section className="content-card providers" aria-label="AI provider management">
    <div className="studio-tools"><div><span className="eyebrow">OPERATIONS</span><h2>AI providers</h2></div>
      <button className="primary-button" disabled={busy||checking||!data} onClick={()=>void refresh()}>
        {checking?"Checking balances…":"Test APIs & refresh balances"}</button></div>
    {notice&&<p role="status">{notice}</p>}
    {!data?!notice&&<p>Loading provider status…</p>:<>
      <div className="provider-totals">
        <div><small>Today · UTC</small><b>{dollars(data.today)}</b></div>
        <div><small>This month · UTC</small><b>{dollars(data.monthly)}</b></div>
        <div><small>Open holds · {data.invoices}</small><b>{dollars(data.held)}</b></div>
      </div>
      <p>Recorded invoice costs across providers. Open holds are separate from settled spending.</p>
      <div className="provider-grid">{data.cards.filter(c=>c.id!=="customers").map(c=>{
        const stale=!!c.checked&&Date.now()/1000-c.checked>300
        const status=!c.configured?"Disabled":!c.online?"No worker signal":c.paused?"Paused":"Enabled"
        return <article key={c.id}>
          <div className="studio-tools"><h3>{names[c.id]}</h3><span className={status==="Enabled"?"p-on":"p-off"}>{status}</span></div>
          <b className="provider-amount">{c.balance===undefined?"—":c.id==="kie"?c.balance+" credits":"$"+c.balance.toFixed(4)}</b>
          <p>{c.status||"Not checked"}{c.checked?" · "+new Date(c.checked*1000).toLocaleString():""}{stale?" · Refresh needed":""}</p>
          {c.clips!==undefined&&<p className={c.clips<=1?"p-low":""}>{c.clips<=1?"Low balance · ":""}≈ {c.clips} {c.clips===1?"clip":"clips"} · {c.id==="kie"?"720p, 5s, audio on · 40 credits":"720p · $0.05 each"}</p>}
          <div className="studio-tools"><small>{c.online?"Worker online":"Worker unverified"} · {c.queued} queued</small>{control(c)}</div>
        </article>
      })}</div>
      {data.cards.filter(c=>c.id==="customers").map(c=><div className="studio-tools customer-control" key={c.id}>
        <div><h3>Customer generation · {!c.configured?"Disabled":c.paused?"Paused":"Allowed"}</h3>
        <p>Requires an available provider and sufficient wallet credits.</p></div>{control(c)}</div>)}
      <small>Pausing stops new submissions. Already submitted tasks can still finish and incur charges.</small>
    </>}
  </section>
}
