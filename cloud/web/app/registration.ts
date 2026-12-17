export async function registrationError(res:Response, path="register"):Promise<string> {
  if (path==="me" && res.status===401) return "Session unavailable (me/401). Open the preview in a new tab and check site cookies."
  if (path==="studio" || path==="admin") return `Account verified. Could not load ${path} (${path}/${res.status}). Reload the page.`
  if (path==="me") return `Session check failed (me/${res.status}).`
  const label = path==="login" ? "Sign-in" : "Registration"
  if (res.status === 403) {
    const body = await res.json().catch(()=>null)
    if (body?.detail === "Origin rejected") {
      const reason = ["client","context","host","origin","preview"].includes(body.reason)
        ? body.reason : "legacy"
      return `${label} blocked (403/${reason}). Open the private port 8080 URL in a new tab.`
    }
    return `${label} denied (403/unidentified). Reopen the preview from Codespaces Ports.`
  }
  if (path==="login" && res.status===401) return "Sign-in failed (login/401). Check your email and password. If you never received a recovery code, check that registration finished."
  if (path==="register" && res.status === 409) return "Account unavailable (409). Try signing in."
  if (res.status === 422) return "Check email and password length (12–128 characters)."
  if (res.status === 429) return "Too many requests (429). Wait a minute before retrying."
  return `${label} failed (HTTP ${res.status}).`
}
