"use client"

import React from "react"
import katex from "katex"

type Part = { kind: "text" | "math" | "display" | "code"; value: string; original: string }

// Parse only explicit delimiters, never invent or rewrite a formula.
// Code spans/fences and escaped dollar signs must not become mathematics.
function escaped(s: string, i: number): boolean {
  let n = 0
  for (let k = i - 1; k >= 0 && s[k] === "\\"; k--) n++
  return n % 2 === 1
}
function findEnd(s: string, token: string, start: number, singleLine: boolean): number {
  for (let i = start; i < s.length; i++) {
    if (singleLine && s[i] === "\n") return -1
    if (s.startsWith(token, i) && !escaped(s, i)) {
      if (token === "$" && (s[i + 1] === "$" || s[i - 1] === "$" || /\s/.test(s[i - 1] || ""))) continue
      return i
    }
  }
  return -1
}
export function splitMath(s: string): Part[] {
  const out: Part[] = []
  let from = 0, i = 0
  const flush = (end: number) => { if (end > from) out.push({kind:"text", value:s.slice(from,end), original:s.slice(from,end)}) }
  while (i < s.length) {
    const start = i
    let open = "", close = "", kind: Part["kind"] = "text"
    if (s[i] === "`" && !escaped(s, i)) {
      open = s.slice(i).match(/^`+/)?.[0] || "`"; close = open; kind = "code"
    } else if (!escaped(s,i)) {
      if (s.startsWith("$$",i)) {open="$$";close="$$";kind="display"}
      else if (s.startsWith("\\[",i)) {open="\\[";close="\\]";kind="display"}
      else if (s.startsWith("\\(",i)) {open="\\(";close="\\)";kind="math"}
      else if (s[i]==="$" && s[i+1] && !/\s/.test(s[i+1])) {open="$";close="$";kind="math"}
    }
    if (!open) { i++; continue }
    const end = findEnd(s,close,i+open.length,kind === "math" || (kind === "code" && open.length < 3))
    if (end < 0) { i+=open.length;continue }
    const value = s.slice(i+open.length,end)
    if (!value.trim()) {i=end+close.length;continue}
    // Common currency prose: do not turn '$5 and $10' into a formula.
    if(open==="$" && /^\d/.test(value) && /\s+[\p{L}]{2,}/u.test(value) && !/[\\=+*/^_{}]/.test(value)){i=end+close.length;continue}
    flush(start);i=end+close.length;out.push({kind,value,original:s.slice(start,i)});from=i
  }
  flush(s.length)
  // Render only explicit, known TeX commands in otherwise plain prose.
  // Do not reinterpret program identifiers, paths, plain underscores or malformed equations.
  if(/(?:```|\b(?:class|public|private|return|import)\s+|[A-Za-z]:\\)/.test(s))return out
  const atoms=/\\(?:mathbb|mathcal|mathbf|mathrm)\{[A-Za-z]+\}(?:[_^](?:\{[A-Za-z0-9+ -]+\}|[A-Za-z0-9]))?|\\(?:alpha|beta|gamma|delta|epsilon|varepsilon|theta|lambda|mu|nu|xi|pi|rho|sigma|tau|phi|varphi|psi|omega|Gamma|Delta|Theta|Lambda|Pi|Sigma|Phi|Psi|Omega|infty|partial|nabla|ll|leq|geq|neq|in|subseteq|cap|cup|times|rightarrow)(?![A-Za-z])(?:[_^](?:\{[A-Za-z0-9+ -]+\}|[A-Za-z0-9]))*/g
  return out.flatMap(part=>{
    if(part.kind!=="text")return [part]
    const pieces:Part[]=[];let offset=0
    for(const m of part.value.matchAll(atoms)){
      const start=m.index??0;if(escaped(part.value,start)||/[A-Za-z0-9_\\]/.test(part.value[start-1]??""))continue
      if(start>offset){const value=part.value.slice(offset,start);pieces.push({kind:"text",value,original:value})}
      pieces.push({kind:"math",value:m[0],original:m[0]});offset=start+m[0].length
    }
    if(offset<part.value.length){const value=part.value.slice(offset);pieces.push({kind:"text",value,original:value})}
    return pieces
  })
}
function Formula({part}: {part:Part}) {
  try {
    const html = katex.renderToString(part.value, {
      displayMode:part.kind==="display", throwOnError:true, trust:false,
      strict:"ignore", maxExpand:500, maxSize:20, output:"htmlAndMathml",
    })
    return <span dir="ltr" style={{display:part.kind==="display"?"block":"inline",overflowX:part.kind==="display"?"auto":undefined}} dangerouslySetInnerHTML={{__html:html}} />
  } catch {
    // Keep the original formula intact if malformed, never silently change it.
    return <span dir="ltr" title="Notation mathématique non interprétée">{part.original}</span>
  }
}
export function QuizMathText({text,className}: {text:string;className?:string}) {
  return <span className={className} style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{splitMath(text).map((p,i)=>p.kind==="text"?<React.Fragment key={i}>{p.value}</React.Fragment>:p.kind==="code"?<code key={i} dir="ltr" style={{whiteSpace:"pre-wrap"}}>{p.value}</code>:<Formula key={i} part={p}/>)}</span>
}
