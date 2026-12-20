type Job = {status:string, lease?:number, created:number}

export function pausedReason(job:Job, kie:boolean, wave:boolean, now=Date.now()/1000) {
  const matched = /^(kie|wave)_(queued|sending|waiting)$/.exec(job.status)
  if (!matched) return ""
  if (matched[2]==="sending" && now >= (job.lease ?? job.created+180)) {
    return "Checking expired submission"
  }
  if (matched[1]==="kie" ? !kie : !wave) {
    return matched[2]==="waiting" ? "Result checks paused" : "Provider offline"
  }
  return ""
}
