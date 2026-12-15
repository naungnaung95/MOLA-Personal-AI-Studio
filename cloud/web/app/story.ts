export function sceneCaptions(text:string, count:number) {
  if (!text.trim()) return []
  const lines = text.replace(/\r\n?/g,"\n").trimEnd().split("\n")
  if (lines.length > count) throw new Error("Use at most one line per selected image.")
  if (lines.some(line => [...line].length > 80 || /[{}\\]/.test(line))) {
    throw new Error("Use up to 80 characters per line without braces or backslashes.")
  }
  return lines
}

export function moveScene(items:string[], index:number, offset:number) {
  const next = [...items]
  const pos = index + offset
  if(index >= 0 && index < next.length && pos >= 0 && pos < next.length) {
    next.splice(pos,0,...next.splice(index,1))
  }
  return next
}
