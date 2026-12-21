"use client"
import {useEffect,useState} from "react"
import "./billing.css"

const reasons={
  wallet:"Wallet and ledger differ",
  provider:"Provider budget mismatch",
  orphan:"Unmatched credit hold",
  delayed:"Held for over an hour",
  settlement:"Invalid capture or release",
  blocked:"Job blocked by hold check"
}
type Issue={kind:keyof typeof reasons,reference:string,account:string,actual:number|null,
  expected:number|null,held:number|null,expected_held:number|null}
type Report={checked:number,count:number,rows:Issue[]}
type Entry={id:string,event:string,delta:number,held:number,created:number}

export function BillingReview({request}:{request:(path:string)=>Promise<Report>}){
  const [report,setReport]=useState<Report>()
  const [refresh,setRefresh]=useState(0)
  const [failure,setFailure]=useState(false)
  useEffect(()=>{
    let active=true
    request("admin/billing").then(r=>{if(active)setReport(r)}).catch(()=>{if(active)setFailure(true)})
    return ()=>{active=false}
  },[refresh,request])
  return <section className="content-card billing-check" aria-label="Billing review">
    <div className="studio-tools"><div><span className="eyebrow">ACCOUNTING</span><h2>Billing review</h2></div>
      <button className="subtle-button" disabled={!report&&!failure} onClick={()=>{
        setFailure(false);setReport(undefined);setRefresh(n=>n+1)
      }}>Run checks</button></div>
    <p>Compares wallets with credit activity and provider budgets with invoices. No balances are changed.</p>
    {failure?<p role="alert">Could not load the report. Run checks again.</p>:!report?<p>Checking records…</p>:<>
      <div className={"billing-result"+(report.count?" warning":"")}>
        <b>{report.count?report.count+" items to review":"No discrepancies found"}</b>
        <small>Checked {new Date(report.checked*1000).toLocaleString()}</small>
      </div>
      {report.count>report.rows.length&&<p>Showing the first {report.rows.length} items.</p>}
      {report.rows.map((r,i)=><article className="billing-issue" key={r.reference+r.kind+i}>
        <b>{reasons[r.kind]}</b><span>{r.account}</span><code>{r.reference}</code>
        {r.actual!==null&&<small>Recorded {r.actual} · Expected {r.expected??"unknown"}</small>}
        {r.held!==null&&<small>Held {r.held}{r.expected_held!==null?" · Expected "+r.expected_held:""}</small>}
      </article>)}
      {!!report.count&&<p>Check job history and invoices before adjusting credits. A long hold can be an active job.</p>}
    </>}
  </section>
}

const labels:Record<string,string>={reserve:"Credits held",release:"Hold released",capture:"Video charged",
  approved:"Payment approved",manual:"Manual adjustment"}
export function CreditActivity({items}:{items:Entry[]}){
  return <section className="content-card billing-log" aria-label="Wallet activity">
    <div className="studio-tools"><h2>Credit activity</h2><small>Latest {items.length} entries</small></div>
    <p>A hold reduces available credits until the job finishes. A release makes those credits available again.</p>
    {!items.length&&<p>No credit activity yet.</p>}
    {items.map(row=>{
      const [kind,ref]=row.event.split(":")
      const amount=row.delta||Math.abs(row.held)
      return <article className="billing-entry" key={row.id}>
        <div><b>{labels[kind]||"Wallet entry"}</b>
        <small>{new Date(row.created*1000).toLocaleString()} {ref&&"· "+ref.slice(0,8)}</small></div>
        <b className={row.delta>0||kind==="release"?"positive":""}>
          {row.delta>0?"+":""}{amount} MOLA {kind==="reserve"?"held":kind==="release"?"released":""}
        </b>
      </article>
    })}
  </section>
}
