"use client"
import {useState} from "react"

export default function Identity({id}:{id:string}){
  const [feedback,setFeedback]=useState("")
  return <div className="mola-identity">
    <span>MOLA ID</span>
    <code>{id}</code>
    <button type="button" aria-label="Copy MOLA ID" className="copy-id" onClick={async()=>{
      try{await navigator.clipboard.writeText(id);setFeedback("Copied")}
      catch{setFeedback("Select the ID to copy it manually.")}
    }}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <rect x="8" y="8" width="13" height="13" rx="3"/><path d="M16 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2"/>
      </svg>
    </button>
    {feedback&&<span role="status">{feedback}</span>}
  </div>
}
