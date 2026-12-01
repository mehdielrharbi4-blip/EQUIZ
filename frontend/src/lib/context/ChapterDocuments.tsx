"use client"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"

type DocumentRow = { id: string; nom: string; taille: number; extraction: "PRET" | "PARTIEL" | "SCAN" }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const maxBytes = 20 * 1024 * 1024
const words = {
 fr: {docs:"Documents", close:"Fermer les documents", file:"Fichier PDF (20 Mio max.)", add:"Déposer le PDF", empty:"Aucun document dans ce chapitre.", view:"Consulter", download:"Télécharger", remove:"Supprimer", confirm:"Retirer ce document ? Il ne sera plus accessible aux étudiants.", loading:"Chargement…", error:"Opération impossible. Vérifiez le fichier ou réessayez.", invalid:"PDF invalide, protégé ou trop volumineux (20 Mio, 250 pages maximum).", retry:"Réessayer", ready:"Texte extrait", partial:"Texte partiel", scan:"Scan sans texte détecté", upload:"Document déposé.", removed:"Document retiré.", busy:"Traitement en cours…"},
 en: {docs:"Documents", close:"Close documents", file:"PDF file (20 MiB max.)", add:"Upload PDF", empty:"No documents in this chapter.", view:"View", download:"Download", remove:"Delete", confirm:"Remove this document? Students will no longer have access.", loading:"Loading…", error:"Operation failed. Check the file or try again.", invalid:"Invalid, protected or oversized PDF (20 MiB, 250 pages maximum).", retry:"Retry", ready:"Text extracted", partial:"Partial text", scan:"No text detected in scan", upload:"Document uploaded.", removed:"Document removed.", busy:"Processing…"},
 ar: {docs:"الوثائق", close:"إغلاق الوثائق", file:"ملف PDF (20 ميبي بايت كحد أقصى)", add:"رفع ملف PDF", empty:"لا توجد وثائق في هذا الفصل.", view:"عرض", download:"تنزيل", remove:"حذف", confirm:"حذف الوثيقة؟ لن تكون متاحة للطلاب.", loading:"جار التحميل…", error:"تعذرت العملية. تحقق من الملف أو أعد المحاولة.", invalid:"ملف PDF غير صالح أو محمي أو كبير (20 ميبي بايت، 250 صفحة كحد أقصى).", retry:"إعادة المحاولة", ready:"تم استخراج النص", partial:"نص جزئي", scan:"لا يوجد نص في الملف الممسوح", upload:"تم رفع الوثيقة.", removed:"تم حذف الوثيقة.", busy:"جار المعالجة…"},
} as const
const conversion = {
 fr: {url:"https://www.ilovepdf.com/fr", label:"Convertir un document en PDF (iLovePDF)", hint:"Word, PowerPoint, Excel : convertissez votre fichier puis déposez le PDF obtenu. Nouvel onglet, service externe. Pour un document confidentiel, exportez en PDF sur votre ordinateur."},
 en: {url:"https://www.ilovepdf.com/", label:"Convert a document to PDF (iLovePDF)", hint:"Word, PowerPoint, Excel: convert your file, then upload the resulting PDF. New tab, external service. For confidential documents, export to PDF on your computer."},
 ar: {url:"https://www.ilovepdf.com/ar", label:"تحويل مستند إلى PDF (iLovePDF)", hint:"Word وPowerPoint وExcel: حوّل الملف ثم ارفع ملف PDF الناتج. خدمة خارجية في علامة تبويب جديدة. للمستندات السرية، صدّر إلى PDF على جهازك."},
} as const
function isRow(value: unknown): value is DocumentRow {
 if (!value || typeof value !== "object") return false
 const d = value as Record<string, unknown>
 return typeof d.id === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(d.id) && typeof d.nom === "string" && typeof d.taille === "number" && ["PRET","PARTIEL","SCAN"].includes(String(d.extraction))
}
async function list(token: string, path: string, signal: AbortSignal) {
 const rows: DocumentRow[] = []
 for (let page=1; page<=10000; page++) {
  const res = await fetch(`${base}${path}?page=${page}`, {headers:{Authorization:`Bearer ${token}`},cache:"no-store",redirect:"error",signal})
  if (!res.ok) throw Error("Request failed")
  const body = await res.json()
  if (body.page!==page || !Array.isArray(body.results) || !body.results.every(isRow) || typeof body.has_next!=="boolean") throw Error("Invalid result")
  rows.push(...body.results)
  if (!body.has_next) return rows
 }
 throw Error("Page limit")
}
export function ChapterDocuments({role, token, moduleId, chapterId, standalone = false}: {role:"TEACHER"|"STUDENT";token:string;moduleId:string;chapterId:string;standalone?:boolean}) {
 const {locale}=useLanguage(); const t=words[locale]
 const [open,setOpen]=useState(standalone)
 const [revision,setRevision]=useState(0)
 const [loaded,setLoaded]=useState<{revision:number;rows:DocumentRow[]|null}|null>(null)
 const [file,setFile]=useState<File|null>(null)
 const [busy,setBusy]=useState(false)
 const [notice,setNotice]=useState<"error"|"invalid"|"upload"|"removed"|null>(null)
 const input=useRef<HTMLInputElement>(null)
 const operation=useRef<AbortController|null>(null)
 const path=`${role.toLowerCase()}/modules/${moduleId}/chapters/${chapterId}/documents/`
 useEffect(()=>{
  if(!open)return
  const c=new AbortController()
  void list(token,path,c.signal).then(rows=>{if(!c.signal.aborted)setLoaded({revision,rows})}).catch(()=>{if(!c.signal.aborted)setLoaded({revision,rows:null})})
  return()=>c.abort()
 },[open,path,revision,token])
 useEffect(()=>()=>operation.current?.abort(),[])
 const rows=loaded?.revision===revision?loaded.rows:undefined
 async function upload(e:FormEvent) {
  e.preventDefault()
  if(operation.current||!file)return
  if(!file.name.toLowerCase().endsWith(".pdf")||file.size<=0||file.size>maxBytes){setNotice("invalid");return}
  const c=new AbortController();operation.current=c;setBusy(true);setNotice(null)
  try {
   const body=new FormData();body.append("file",file)
   const res=await fetch(base+path,{method:"POST",headers:{Authorization:`Bearer ${token}`},body,signal:c.signal,redirect:"error",cache:"no-store"})
   if(c.signal.aborted)return
   if(res.status===400){setNotice("invalid");return}
   if(!res.ok||!isRow(await res.json()))throw Error("Upload failed")
   if(c.signal.aborted)return
   setFile(null);if(input.current)input.current.value="";setNotice("upload");setRevision(n=>n+1)
  }catch{if(!c.signal.aborted)setNotice("error")}
  finally{if(!c.signal.aborted){operation.current=null;setBusy(false)}}
 }
 async function action(row:DocumentRow,kind:"view"|"download"|"remove") {
  if(operation.current)return
  if(kind==="remove"&&!window.confirm(t.confirm))return
  const popup=kind==="view"?window.open("about:blank","_blank"):null
  if(kind==="view"&&!popup){setNotice("error");return}
  if(popup)popup.opener=null
  const c=new AbortController();operation.current=c;setBusy(true);setNotice(null)
  try {
   const res=await fetch(base+path+row.id+(kind==="remove"?"/":"/file/"),{method:kind==="remove"?"DELETE":"GET",headers:{Authorization:`Bearer ${token}`},signal:c.signal,cache:"no-store",redirect:"error"})
   if(!res.ok)throw Error("Request failed")
   if(kind==="remove"){if(!c.signal.aborted){setRevision(n=>n+1);setNotice("removed")}return}
   const pdf=await res.blob()
   if(c.signal.aborted){popup?.close();return}
   if(pdf.type.split(";")[0]!=="application/pdf"||pdf.size!==row.taille)throw Error("Invalid file")
   const url=URL.createObjectURL(pdf)
   if(popup){popup.location.replace(url)}else{const a=document.createElement("a");a.href=url;a.download=row.nom;document.body.appendChild(a);a.click();a.remove()}
   window.setTimeout(()=>URL.revokeObjectURL(url),60000)
  }catch{popup?.close();if(!c.signal.aborted)setNotice("error")}
  finally{if(!c.signal.aborted){operation.current=null;setBusy(false)}}
 }
 return <div style={{width:"100%",marginBlock:"8px"}}>
  {!standalone&&<button type="button" className="v8-secondary v8-auto" disabled={busy} aria-expanded={open} onClick={()=>{setOpen(!open);if(!open)setRevision(n=>n+1)}}>{open?t.close:t.docs}</button>}
  {open&&<div className="v8-card" style={{marginBlockStart:8}}>
   {notice&&<p role={notice==="error"||notice==="invalid"?"alert":"status"}>{t[notice]}</p>}
   {role==="TEACHER"&&<form onSubmit={upload}><label className="v8-field">{t.file}<input ref={input} type="file" accept="application/pdf,.pdf" disabled={busy} onChange={e=>setFile(e.target.files?.[0]??null)}/></label><button type="submit" className="v8-primary v8-auto" disabled={busy||!file}>{busy?t.busy:t.add}</button></form>}
   {role==="TEACHER"&&<div style={{marginBlock:"12px"}}><a href={conversion[locale].url} target="_blank" rel="noopener noreferrer" className="v8-secondary v8-auto" style={{display:"inline-block",textDecoration:"none",maxWidth:"100%",whiteSpace:"normal"}}>{conversion[locale].label} ↗</a><p className="v8-hint" style={{marginBlockStart:8}}>{conversion[locale].hint}</p></div>}
   {rows===undefined?<p role="status">{t.loading}</p>:rows===null?<><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>setRevision(n=>n+1)}>{t.retry}</button></>:rows.length===0?<p>{t.empty}</p>:<ul>{rows.map(d=><li key={d.id} style={{paddingBlock:8}}><p><strong>{d.nom}</strong> · {(d.taille/1024/1024).toFixed(2)} MiB</p><p className="v8-hint">{t[d.extraction==="PRET"?"ready":d.extraction==="PARTIEL"?"partial":"scan"]}</p><div className="v8-actions"><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"view")}>{t.view}</button><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"download")}>{t.download}</button>{role==="TEACHER"&&<button type="button" className="v8-secondary eq-delete-chapter" disabled={busy} onClick={()=>void action(d,"remove")}>{t.remove}</button>}</div></li>)}</ul>}
  </div>}
 </div>
}
