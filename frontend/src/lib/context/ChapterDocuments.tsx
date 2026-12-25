"use client"

import { EmptyState } from "./EmptyState"
import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"
import {Popup} from "./Popup"
import "./chapter-docs.css"

export type DocumentRow = { id: string; nom: string; taille: number; extraction?: "PENDING" | "READY" | "NO_TEXT" | "FAILED" }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const maxBytes = 20 * 1024 * 1024
const words = {
 fr: {docs:"Documents", close:"Fermer les documents", file:"Fichier PDF (20 Mio max.)", add:"Déposer le PDF", empty:"Aucun document dans ce chapitre.", view:"Consulter", download:"Télécharger", remove:"Supprimer", confirm:"Retirer ce document ? Il ne sera plus accessible aux étudiants.", loading:"Chargement…", error:"Opération impossible. Vérifiez le fichier ou réessayez.", invalid:"PDF invalide, protégé ou trop volumineux (20 Mio, 250 pages maximum).", retry:"Réessayer", ready:"Texte extrait", partial:"Texte partiel", scan:"Scan sans texte détecté", upload:"Document déposé.", removed:"Document retiré.", busy:"Traitement en cours…"},
 en: {docs:"Documents", close:"Close documents", file:"PDF file (20 MiB max.)", add:"Upload PDF", empty:"No documents in this chapter.", view:"View", download:"Download", remove:"Delete", confirm:"Remove this document? Students will no longer have access.", loading:"Loading…", error:"Operation failed. Check the file or try again.", invalid:"Invalid, protected or oversized PDF (20 MiB, 250 pages maximum).", retry:"Retry", ready:"Text extracted", partial:"Partial text", scan:"No text detected in scan", upload:"Document uploaded.", removed:"Document removed.", busy:"Processing…"},
 ar: {docs:"الوثائق", close:"إغلاق الوثائق", file:"ملف PDF (20 ميبي بايت كحد أقصى)", add:"رفع ملف PDF", empty:"لا توجد وثائق في هذا الفصل.", view:"عرض", download:"تنزيل", remove:"حذف", confirm:"حذف الوثيقة؟ لن تكون متاحة للطلاب.", loading:"جار التحميل…", error:"تعذرت العملية. تحقق من الملف أو أعد المحاولة.", invalid:"ملف PDF غير صالح أو محمي أو كبير (20 ميبي بايت، 250 صفحة كحد أقصى).", retry:"إعادة المحاولة", ready:"تم استخراج النص", partial:"نص جزئي", scan:"لا يوجد نص في الملف الممسوح", upload:"تم رفع الوثيقة.", removed:"تم حذف الوثيقة.", busy:"جار المعالجة…"},
} as const
const fileMessages = {
 fr:{nonpdf:"Convertissez ce document en PDF avant le dépôt.",size:"Le fichier doit peser entre 1 octet et 20 Mio.",protected:"Retirez la protection du PDF avant le dépôt.",pages:"Le PDF doit contenir entre 1 et 250 pages.",unreadable:"Le PDF est illisible."},
 en:{nonpdf:"Convert this document to PDF before uploading.",size:"The file must be between 1 byte and 20 MiB.",protected:"Remove PDF protection before uploading.",pages:"The PDF must contain 1 to 250 pages.",unreadable:"The PDF is unreadable."},
 ar:{nonpdf:"حوّل الملف إلى PDF قبل رفعه.",size:"يجب ألا يتجاوز حجم الملف 20 ميبيبايت.",protected:"أزل حماية الملف قبل رفعه.",pages:"يجب أن يحتوي الملف على 1 إلى 250 صفحة.",unreadable:"ملف PDF غير قابل للقراءة."},
} as const
type FileNotice = "nonpdf"|"size"|"protected"|"pages"|"unreadable"
const conversion = {
 fr: {url:"https://www.ilovepdf.com/fr", label:"Convertir un document en PDF (iLovePDF)", hint:"Word, PowerPoint, Excel : convertissez votre fichier puis déposez le PDF obtenu. Nouvel onglet, service externe. Pour un document confidentiel, exportez en PDF sur votre ordinateur."},
 en: {url:"https://www.ilovepdf.com/", label:"Convert a document to PDF (iLovePDF)", hint:"Word, PowerPoint, Excel: convert your file, then upload the resulting PDF. New tab, external service. For confidential documents, export to PDF on your computer."},
 ar: {url:"https://www.ilovepdf.com/ar", label:"تحويل مستند إلى PDF (iLovePDF)", hint:"Word وPowerPoint وExcel: حوّل الملف ثم ارفع ملف PDF الناتج. خدمة خارجية في علامة تبويب جديدة. للمستندات السرية، صدّر إلى PDF على جهازك."},
} as const
const splitPdf = {
 fr: {url:"https://www.ilovepdf.com/fr/diviser_pdf", label:"Diviser un PDF volumineux (iLovePDF)", hint:"Maximum par PDF : 20 Mio, 250 pages. Divisez votre cours par parties cohérentes (Tome 1, Tome 2…), puis déposez-les dans le même chapitre, un fichier à la fois. Service externe facultatif : ne transmettez que les documents autorisés ; pour un document confidentiel, utilisez un outil local."},
 en: {url:"https://www.ilovepdf.com/split_pdf", label:"Split a large PDF (iLovePDF)", hint:"Maximum per PDF: 20 MiB, 250 pages. Split the course into coherent parts (Volume 1, Volume 2…), then upload them to the same chapter, one file at a time. Optional external service: upload only authorized documents; use an offline tool for confidential files."},
 ar: {url:"https://www.ilovepdf.com/ar/split_pdf", label:"تقسيم ملف PDF كبير (iLovePDF)", hint:"الحد لكل ملف: 20 ميبي بايت و250 صفحة ومليون حرف مستخرج. قسّم الدرس إلى أجزاء مترابطة (الجزء الأول، الجزء الثاني…) وارفعها في الفصل نفسه، ملفًا واحدًا في كل مرة. الخدمة الخارجية اختيارية: لا ترسل إلا الوثائق المسموح بها، واستخدم أداة محلية للملفات السرية."},
} as const
export function isRow(value: unknown): value is DocumentRow {
 if (!value || typeof value !== "object") return false
 const d = value as Record<string, unknown>
 return typeof d.id === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(d.id) && typeof d.nom === "string" && typeof d.taille === "number"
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
export function ChapterDocuments({role, token, moduleId, chapterId, standalone = false, view, onUploaded}: {role:"TEACHER"|"STUDENT";token:string;moduleId:string;chapterId:string;standalone?:boolean;view?:"library"|"upload";onUploaded?:()=>void}) {
 const {locale}=useLanguage(); const t=words[locale]; const x=fileMessages[locale]
 const [open,setOpen]=useState(standalone)
 const [localView,setLocalView]=useState<"library"|"upload">("library")
 const uploadView=role==="TEACHER"&&(view??localView)==="upload"
 const ui={fr:{upload:"Déposer un PDF",library:"Retour aux documents",heading:"Déposer un document pédagogique",ocr:"OCR"},en:{upload:"Upload a PDF",library:"Back to documents",heading:"Upload a course document",ocr:"OCR"},ar:{upload:"رفع ملف PDF",library:"العودة إلى الوثائق",heading:"رفع وثيقة تعليمية",ocr:"التعرف على النص"}}[locale]
 const [revision,setRevision]=useState(0)
 const [loaded,setLoaded]=useState<{revision:number;path:string;token:string;rows:DocumentRow[]|null}|null>(null)
 const [file,setFile]=useState<File|null>(null)
 const [busy,setBusy]=useState(false)
 const [notice,setNotice]=useState<"error"|"invalid"|"upload"|"removed"|null>(null)
 const [fileNotice,setFileNotice]=useState<FileNotice|null>(null)
 const input=useRef<HTMLInputElement>(null)
 const operation=useRef<AbortController|null>(null)
 const path=`${role.toLowerCase()}/modules/${moduleId}/chapters/${chapterId}/documents/`
 useEffect(()=>{
  if(!open||uploadView)return
  const c=new AbortController()
  async function refresh() {
   try {
    const rows=await list(token,path,c.signal)
    if(!c.signal.aborted){setLoaded({revision,path,token,rows})}
   } catch {
    if(!c.signal.aborted){setLoaded(previous=>previous?.revision===revision&&previous.path===path&&previous.token===token?previous:{revision,path,token,rows:null})}
   }
  }
  void refresh()
  return()=>c.abort()
 },[open,path,revision,token,role,uploadView])
 useEffect(()=>()=>operation.current?.abort(),[])
 const rows=loaded?.revision===revision&&loaded.path===path&&loaded.token===token?loaded.rows:undefined
 function selectFile(next:File|null){
  setNotice(null);setFileNotice(null)
  const issue=next&&!next.name.toLowerCase().endsWith(".pdf")?"nonpdf":next&&(next.size<=0||next.size>maxBytes)?"size":null
  if(issue){setFile(null);if(input.current)input.current.value="";setFileNotice(issue);return}
  setFile(next)
 }
 async function upload(e:FormEvent) {
  e.preventDefault()
  if(operation.current||!file)return
  if(!file.name.toLowerCase().endsWith(".pdf")||file.size<=0||file.size>maxBytes){selectFile(file);return}
  const c=new AbortController();operation.current=c;setBusy(true);setNotice(null);setFileNotice(null)
  try {
   const body=new FormData();body.append("file",file)
   const res=await fetch(base+path,{method:"POST",headers:{Authorization:`Bearer ${token}`},body,signal:c.signal,redirect:"error",cache:"no-store"})
   if(c.signal.aborted)return
   if(res.status===400){
    const error=await res.json().catch(()=>({}))
    const issue=error.code==="PDF_PROTECTED"?"protected":error.code==="PDF_PAGE_LIMIT"?"pages":error.code==="PDF_UNREADABLE"?"unreadable":null
    if(issue)setFileNotice(issue);else setNotice("invalid")
    setFile(null);if(input.current)input.current.value="";return
   }
   if(!res.ok||!isRow(await res.json()))throw Error("Upload failed")
   if(c.signal.aborted)return
   setFile(null);if(input.current)input.current.value="";setNotice("upload");setRevision(n=>n+1);onUploaded?.();if(view===undefined)setLocalView("library")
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
   {notice&&<Popup error={notice==="error"||notice==="invalid"} onClose={()=>setNotice(null)}>{t[notice]}</Popup>}
   {role==="TEACHER"&&view===undefined&&<div className="v8-header"><button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={()=>{setLocalView(uploadView?"library":"upload");setFile(null);setNotice(null);setFileNotice(null)}}>{uploadView?ui.library:ui.upload}</button></div>}
   {uploadView&&fileNotice&&<Popup error onClose={()=>setFileNotice(null)}>{x[fileNotice]}</Popup>}
   {uploadView&&<h3>{ui.heading}</h3>}
   {uploadView&&<form onSubmit={upload}><span className="eqx-file-title">{t.file}</span>
    {file?<div className="eqx-file"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M6 2h9l4 4v16H6z M14 2v5h5"/><path d="M9 13h7 M9 17h5"/></svg><div><strong>{file.name}</strong><span>{(file.size/1024/1024).toFixed(2)} Mio</span></div><button type="button" disabled={busy} aria-label="Retirer le PDF" title="Retirer le PDF" onClick={()=>{setFile(null);if(input.current)input.current.value=""}}>&times;</button></div>
    :<label className="eqx-drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy)selectFile(e.dataTransfer.files?.[0]??null)}}><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M12 16V4 M7 9l5-5 5 5 M4 15v5h16v-5"/></svg><strong>Glissez votre PDF ici</strong><span>ou cliquez pour parcourir</span><input ref={input} className="eqx-file-input" aria-label={t.file} type="file" accept="application/pdf,.pdf" disabled={busy} onChange={e=>selectFile(e.target.files?.[0]??null)}/></label>}
    <button type="submit" className="v8-primary v8-auto" disabled={busy||!file}>{busy?t.busy:t.add}</button></form>}
   {uploadView&&<div className="eq-ext">{[conversion[locale],splitPdf[locale]].map(item=><div key={item.url}><a href={item.url} target="_blank" rel="noopener noreferrer">{item.label} &#8599;</a><p>{item.hint}</p></div>)}</div>}
   {!uploadView && (rows === undefined ? <WorkspaceLoading label={t.loading} compact /> :
    rows === null ? <><p role="alert">{t.error}</p><button type="button" className="v8-secondary" onClick={() => setRevision(value => value + 1)}>{t.retry}</button></> :
    rows.length === 0 ? <EmptyState title={t.empty} /> : <ul>{rows.map(row => <li key={row.id} className="eq-document-row">
      <p><strong>{row.nom}{role === "TEACHER" && row.extraction ? ` · ${row.extraction === "READY" ? "Analysé" : row.extraction === "FAILED" ? "Échec analyse" : row.extraction === "NO_TEXT" ? "Sans texte" : "Analyse en cours"}` : ""}</strong> · {(row.taille / 1024 / 1024).toFixed(2)} Mio</p>
      <div className="v8-actions">
        <button type="button" className="v8-secondary" disabled={busy} onClick={() => void action(row, "view")}>{t.view}</button>
        <button type="button" className="v8-secondary" disabled={busy} onClick={() => void action(row, "download")}>{t.download}</button>
        {role === "TEACHER" && <button type="button" className="v8-secondary eq-delete-chapter" disabled={busy} onClick={() => void action(row, "remove")}>{t.remove}</button>}
      </div>
    </li>)}</ul>)}
  </div>}
 </div>
}
