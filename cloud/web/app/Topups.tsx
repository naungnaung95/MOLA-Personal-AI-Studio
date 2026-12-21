"use client"
import {useState} from "react"
import "./topups.css"

type Payment = {id:string,method:string,reference:string,credits:number,created:number,
  status:string,email:string,owner:string,proof_created:number}
type Controls = {request:(path:string,data?:object,initial?:boolean,method?:"POST")=>Promise<unknown>,refresh:()=>Promise<void>}
const channel=(method:string)=>method==="kbzpay"?"KBZPay":method==="wavepay"?"WavePay":"Legacy"
const price=(credits:number)=>(credits*500).toLocaleString("en-US")+" Ks"
const stamp=(p:Payment)=>new Date(p.created*1000).toLocaleString()
export function Topup({request,refresh,packs}:Controls & {packs:number[]}){
  const [pack,setPack]=useState(packs[0])
  const [busy,setBusy]=useState(false)
  const [note,setNote]=useState("")
  return <section className="content-card receipt-panel" aria-label="Submit a receipt">
    <div className="receipt-line"><h2>Submit a receipt</h2><span>Test mode</span></div>
    <p>Use a fictional transaction and a sample screenshot. A reviewer must approve the request before credits appear.</p>
    <form onSubmit={async e=>{
      e.preventDefault()
      if(busy)return
      const form=e.currentTarget
      const data=new FormData(form)
      const file=data.get("file")
      if(!(file instanceof File)||!file.size||file.size>5000000){setNote("Choose a JPG or PNG up to 5 MB.");return}
      setBusy(true);setNote("")
      try{
        await request("topups",data)
        form.reset();setPack(packs[0])
        setNote("Receipt submitted. Awaiting review.")
        await refresh().catch(()=>setNote("Submitted. Refresh Wallet to see the request."))
      }catch(error){setNote(error instanceof Error?error.message:"Check your requests before retrying.")}
      finally{setBusy(false)}
    }}>
      <fieldset disabled={busy}>
        <label>Payment method<select name="method"><option value="kbzpay">KBZPay</option><option value="wavepay">WavePay</option></select></label>
        <label>Credit package<select name="credits" value={pack} onChange={e=>setPack(Number(e.target.value))}>
          {packs.map(n=><option key={n} value={n}>{n} MOLA · {price(n)}</option>)}
        </select></label>
        <label>Transaction reference<input name="reference" autoComplete="off" required minLength={4} maxLength={64} pattern={"[a-zA-Z0-9\\-]+"} placeholder="Letters, numbers and hyphens"/></label>
        <label>Receipt screenshot<input type="file" name="file" required accept="image/png,image/jpeg"/></label>
      </fieldset>
      <p>JPG or PNG · 5 MB max · Accessible for 30 days. Keep personal details and PINs out of the image.</p>
      <div className="receipt-line"><b>{price(pack)} · {pack} MOLA</b>
        <button className="primary-button" disabled={busy}>{busy?"Submitting…":"Submit for review"}</button>
      </div>
    </form>
    {note&&<p role="status">{note}</p>}
  </section>
}

export function PaymentHistory({items}:{items:Payment[]}){
  return <section className="content-card receipt-panel" aria-label="Payment requests">
    <h2>Payment requests</h2>
    {!items.length&&<p>No requests yet.</p>}
    {items.map(p=><div className="receipt-line receipt-item" key={p.id}>
      <div><b>{channel(p.method)} · {p.credits} MOLA</b><p>{p.reference} · {stamp(p)}</p></div>
      <span data-state={p.status}>{p.status}</span>
    </div>)}
  </section>
}

export function Review({items,request,refresh}:Controls & {items:Payment[]}){
  const [busy,setBusy]=useState(false)
  const [note,setNote]=useState("")
  async function decide(p:Payment,approve:boolean,data?:object){
    if(busy||!confirm(approve?"Add "+p.credits+" MOLA to "+p.email+" for "+p.reference+"?":"Reject "+p.reference+" without adding credits?"))return
    setBusy(true);setNote("")
    try{
      await request("admin/payment/"+p.id+"?approve="+approve,data,false,"POST")
      setNote(approve?"Approved. Credits added.":"Rejected. No credits added.")
      await refresh().catch(()=>setNote("Decision saved. Refresh to update the list."))
    }catch(error){setNote(error instanceof Error?error.message:"Refresh to check the decision.")}
    finally{setBusy(false)}
  }
  return <div className="page-stack receipt-panel">
    <section className="content-card">
      <div className="receipt-line"><h2>Payment review</h2><button disabled={busy} className="subtle-button" onClick={()=>refresh().catch(()=>setNote("Could not refresh."))}>Refresh requests</button></div>
      <p>Test mode · Check the transaction against the receiving account record. A screenshot alone cannot verify a payment.</p>
      {note&&<p role="status">{note}</p>}
      {!items.length&&<p>No pending reviews.</p>}
    </section>
    {items.map(p=>{
      const expired=Date.now()>=(p.proof_created+2592000)*1000
      const legacy=channel(p.method)==="Legacy"
      return <section key={p.id} className="content-card">
        <div className="receipt-line"><b>{p.email}</b><strong>{p.credits} MOLA</strong></div>
        <p>{channel(p.method)} · {p.reference} · {stamp(p)}</p>
        {!legacy&&<p>Expected amount · {price(p.credits)}</p>}
        {expired?<p>Proof expired</p>:<a href={"/api/admin/proof/"+p.id}>Download receipt</a>}
        <form onSubmit={e=>{
          e.preventDefault()
          const fields=new FormData(e.currentTarget)
          void decide(p,true,legacy?undefined:{reference:fields.get("reference"),amount_mmk:Number(fields.get("amount")),verified:fields.has("verified")})
        }}>
          {!expired&&!legacy&&<fieldset disabled={busy}>
            <label>Reference from account record<input required name="reference" autoComplete="off" maxLength={64}/></label>
            <label>Amount received in MMK<input required name="amount" type="number" min={1}/></label>
          </fieldset>}
          {!expired&&<label className="receipt-confirm"><input type="checkbox" required name="verified"/> I verified the recipient, amount and reference.</label>}
          <div className="receipt-line">
            <button type="button" className="subtle-button" disabled={busy} onClick={()=>decide(p,false)}>Reject</button>
            {!expired&&<button className="primary-button" disabled={busy}>Approve and add credits</button>}
          </div>
        </form>
      </section>
    })}
  </div>
}
