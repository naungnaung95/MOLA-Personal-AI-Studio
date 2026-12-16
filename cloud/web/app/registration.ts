export async function registrationError(res:Response):Promise<string> {
  if (res.status === 403) {
    const body = await res.json().catch(()=>null)
    if (body?.detail === "Origin rejected") {
      const reason = ["client","context","host","origin","preview"].includes(body.reason)
        ? body.reason : "legacy"
      return `MOLA blocked registration (403/${reason}). Open the private port 8080 URL in a new tab.`
    }
    return "Access denied (403/unidentified). Reopen the preview from Codespaces Ports."
  }
  if (res.status === 409) return "Account unavailable (409). Try signing in."
  if (res.status === 422) return "Check email and password length (12–128 characters)."
  if (res.status === 429) return "Too many requests (429). Wait a minute before retrying."
  return `Registration failed (HTTP ${res.status}).`
}
