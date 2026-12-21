"use client"
import {useEffect,useState} from "react"
import "./customer.css"
import Identity from "./Identity"

type Detail = {
  email:string, suspended:number, balance:number, reserved:number, cents:number,
  limit:number|null, today:number, more:boolean,
  jobs:{id:string,created:number,status:string,source:string,cents:number|null}[]
}
type Props = {
  owner:string, request:(path:string,body?:object)=>Promise<any>,
  refresh:()=>Promise<void>
}
const usd=(cents:number)=>"$"+(cents/100).toFixed(2)

export default function Customer({owner,request,refresh}:Props){
  const [info,setInfo]=useState<Detail>()
  const [offset,setOffset]=useState(0)
  const [version,setVersion]=useState(0)
  const [saving,setSaving]=useState(false)
  const [message,setMessage]=useState("")
  const [failed,setFailed]=useState(false)
  const path="admin/customers/"+owner
  useEffect(()=>{
    let active=true
    setFailed(false)
    request(path+"?offset="+offset).then(data=>{if(active)setInfo(data)})
      .catch(()=>{if(active)setFailed(true)})
    return ()=>{active=false}
  },[path,request,offset,version])

  function reload(next=offset){
    setInfo(undefined)
    setOffset(next)
    setVersion(v=>v+1)
  }
  async function save(route:string,body:object,question:string){
    if(saving||!info||!confirm(question+"\n"+info.email))return
    setSaving(true)
    setMessage("")
    try{
      await request(route,body)
      setMessage("Saved.")
      reload()
      await refresh().catch(()=>setMessage("Saved. Refresh Admin for the latest transaction list."))
    }catch(e){
      setMessage((e instanceof Error?e.message:"Unable to confirm update.")+" Check the account before retrying.")
    }finally{setSaving(false)}
  }
  if(failed)return <p role="alert">Could not load account. <button onClick={()=>reload()}>Retry</button></p>
  if(!info)return <p role="status">Loading customer…</p>
  const action=info.suspended?"Restore":"Suspend"
  return <section className="customer" aria-label="Customer management">
    <div className="studio-tools">
      <div><b>{info.suspended?"Suspended":"Active"}</b></div>
      <button className="text-action" disabled={saving} onClick={()=>{setMessage("");reload()}}>Refresh account</button>
      <button className="subtle-button" disabled={saving} onClick={()=>save("admin/suspend/"+owner+"?block="+!info.suspended,{},action+" this account?"+(info.suspended?"":" Active sessions will end."))}>{action} account</button>
    </div>
    <Identity id={owner}/>
    <div className="customer-metrics">
      <div>Available MOLA<strong>{info.balance-info.reserved}</strong></div>
      <div>Held MOLA<strong>{info.reserved}</strong></div>
      <div>AI videos today<strong>{info.today} / {info.limit??"∞"}</strong></div>
      <div>Recorded provider cost<strong>{usd(info.cents)}</strong></div>
    </div>
    {message&&<p role="status">{message}</p>}
    <form onSubmit={e=>{
      e.preventDefault()
      const value=String(new FormData(e.currentTarget).get("limit"))
      void save(path+"/limit",{limit:value===""?null:Number(value)},value===""?"Remove the daily limit?":"Set the daily limit to "+value+"?")
    }}>
      <label>Daily AI video limit<input name="limit" type="number" min={0} max={100000} defaultValue={info.limit??""} placeholder="Unlimited"/></label>
      <button disabled={saving}>Save limit</button>
    </form>
    <p>KIE and WaveSpeed share this limit. Queued requests count even if they fail. Resets at 00:00 UTC (06:30 Myanmar). Leave blank for unlimited or enter 0 to pause.</p>
    {!info.suspended&&<details>
      <summary>Adjust credits</summary>
      <p>Verify the payment first. Use a unique reference for each correction.</p>
      <form onSubmit={e=>{
        e.preventDefault()
        const fields=new FormData(e.currentTarget)
        const reference=String(fields.get("reference")).toUpperCase()
        const amount_mmk=Number(fields.get("amount"))
        const delta=Number(fields.get("delta"))
        if(!delta){setMessage("Enter a nonzero credit change.");return}
        void save("admin/manual/"+owner,{reference,amount_mmk,delta,confirmed:true},
          "Record "+reference+" · "+amount_mmk+" MMK · "+delta+" MOLA?")
      }}>
        <label>Transaction reference<input name="reference" minLength={4} maxLength={64} pattern={"[A-Za-z0-9\\-]+"} required/></label>
        <label>MMK (0 for correction)<input name="amount" type="number" required min={0} max={1e12}/></label>
        <label>MOLA to add or deduct<input name="delta" type="number" required min={-100000} max={100000}/></label>
        <button disabled={saving}>Record adjustment</button>
      </form>
    </details>}
    <h3>Generation history</h3>
    {!info.jobs.length&&<p>No jobs on this page.</p>}
    {info.jobs.map(job=><div className="customer-job" key={job.id}>
      <div><b>{job.source}</b> · {job.status.replace(/_/g," ")}<br/>
        <small>{new Date(job.created*1000).toLocaleString()} · {job.id.slice(0,8)}</small></div>
      <span>{job.cents===null?"No recorded cost":usd(job.cents)}</span>
    </div>)}
    <div className="studio-tools">
      {offset>0&&<button disabled={saving} onClick={()=>reload(offset-10)}>Newer jobs</button>}
      {info.more&&<button disabled={saving} onClick={()=>reload(offset+10)}>Older jobs</button>}
    </div>
    <h3>Creations</h3>
  </section>
}
