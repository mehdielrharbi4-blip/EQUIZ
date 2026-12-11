"use client"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"

import { orientationLabels } from "./QuizOrientations"

type AnalysisState = "PENDING" | "ANALYZING" | "READY" | "FAILED" | "BLOCKED"
type AnalysisStatus = { state: AnalysisState; saved_passages: number }
const reserveLabels = {
 PREPARING:"Préparation en cours", READY:"Réserve prête", INSUFFICIENT:"Réserve insuffisante", QUOTA_WAIT:"Attente de quota", RETRY_SCHEDULED:"Nouvelle tentative planifiée"
} as const
export type ReserveStatus = { state: keyof typeof reserveLabels; validated_count:number; ready:boolean; replenishment_pending:boolean; retry_at:string|null; target_count?:number; filled_count?:number; completed_groups?:number; total_groups?:number; groups?:{key:string;count:number;target:number}[] }
export function isReserve(value:unknown):value is ReserveStatus {
 if (!value || typeof value !== "object") return false
 const r=value as Record<string,unknown>
 const natural=(n:unknown):n is number=>typeof n==="number"&&Number.isInteger(n)&&n>=0
 if ([r.target_count,r.filled_count,r.completed_groups,r.total_groups].some(v=>v!==undefined&&!natural(v)))return false
 if (r.groups!==undefined&&(!Array.isArray(r.groups)||!r.groups.every(g=>g&&typeof g.key==="string"&&natural(g.count)&&natural(g.target))))return false
 return Object.prototype.hasOwnProperty.call(reserveLabels,String(r.state)) && typeof r.validated_count === "number" && Number.isInteger(r.validated_count) && r.validated_count>=0 && typeof r.ready === "boolean" && typeof r.replenishment_pending === "boolean" && (r.retry_at===null || (typeof r.retry_at === "string" && Number.isFinite(Date.parse(r.retry_at))))
}
export function ReserveIndicator({reserve}:{reserve:ReserveStatus}) {
 const target=reserve.target_count??0, progress=target>0?Math.min(100,Math.round((reserve.filled_count??reserve.validated_count)*100/target)):0
 return <div className="eq-reserve-status"><div className="eq-reserve-head"><strong>{reserveLabels[reserve.state]}</strong><span>{target>0?(reserve.filled_count??Math.min(reserve.validated_count,target)):reserve.validated_count}{target>0?` / ${target}`:""} questions</span></div>{target>0&&<div className="eq-reserve-track" role="progressbar" aria-label="Remplissage de la réserve" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}><span style={{width:`${progress}%`}}/></div>}{target>0&&reserve.filled_count!==undefined&&reserve.validated_count!==reserve.filled_count&&<small>{reserve.validated_count} questions distinctes stockées au total</small>}{reserve.total_groups!==undefined&&<small>{reserve.completed_groups??0} / {reserve.total_groups} combinaisons complètes</small>}{reserve.groups?.length?<details className="eq-reserve-details"><summary>Détail par combinaison</summary>{reserve.groups.map(g=>{const [d,,o]=g.key.split(":");return <div key={g.key}><span>{orientationLabels[o]??o} · {d==="easy"?"Facile":d==="medium"?"Intermédiaire":"Difficile"}</span><strong>{g.count}/{g.target}</strong></div>})}</details>:null}{reserve.retry_at&&<small>Reprise automatique à partir du <time dateTime={reserve.retry_at}>{new Date(reserve.retry_at).toLocaleString("fr",{dateStyle:"short",timeStyle:"short"})}</time>. Les questions existantes sont conservées.</small>}</div>
}
export type DocumentRow = { id: string; nom: string; taille: number; extraction: "PRET" | "PARTIEL" | "SCAN"; analysis?: AnalysisStatus; reserve?: ReserveStatus; extraction_pending?: boolean; extraction_failed?: boolean }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const maxBytes = 20 * 1024 * 1024
const words = {
 fr: {docs:"Documents", close:"Fermer les documents", file:"Fichier PDF (20 Mio max.)", add:"Déposer le PDF", empty:"Aucun document dans ce chapitre.", view:"Consulter", download:"Télécharger", remove:"Supprimer", confirm:"Retirer ce document ? Il ne sera plus accessible aux étudiants.", loading:"Chargement…", error:"Opération impossible. Vérifiez le fichier ou réessayez.", invalid:"PDF invalide, protégé ou trop volumineux (20 Mio, 250 pages maximum).", retry:"Réessayer", ready:"Texte extrait", partial:"Texte partiel", scan:"Scan sans texte détecté", upload:"Document déposé.", removed:"Document retiré.", busy:"Traitement en cours…"},
 en: {docs:"Documents", close:"Close documents", file:"PDF file (20 MiB max.)", add:"Upload PDF", empty:"No documents in this chapter.", view:"View", download:"Download", remove:"Delete", confirm:"Remove this document? Students will no longer have access.", loading:"Loading…", error:"Operation failed. Check the file or try again.", invalid:"Invalid, protected or oversized PDF (20 MiB, 250 pages maximum).", retry:"Retry", ready:"Text extracted", partial:"Partial text", scan:"No text detected in scan", upload:"Document uploaded.", removed:"Document removed.", busy:"Processing…"},
 ar: {docs:"الوثائق", close:"إغلاق الوثائق", file:"ملف PDF (20 ميبي بايت كحد أقصى)", add:"رفع ملف PDF", empty:"لا توجد وثائق في هذا الفصل.", view:"عرض", download:"تنزيل", remove:"حذف", confirm:"حذف الوثيقة؟ لن تكون متاحة للطلاب.", loading:"جار التحميل…", error:"تعذرت العملية. تحقق من الملف أو أعد المحاولة.", invalid:"ملف PDF غير صالح أو محمي أو كبير (20 ميبي بايت، 250 صفحة كحد أقصى).", retry:"إعادة المحاولة", ready:"تم استخراج النص", partial:"نص جزئي", scan:"لا يوجد نص في الملف الممسوح", upload:"تم رفع الوثيقة.", removed:"تم حذف الوثيقة.", busy:"جار المعالجة…"},
} as const
const extractionWords = {
 fr:{failed:"Extraction en échec — consulter le journal du worker",pending:"Extraction en attente / en cours",after:"Analyse automatique après extraction",nonpdf:"Ce fichier n’est pas un PDF. Convertissez-le en PDF avant de le sélectionner.",size:"Le PDF doit avoir une taille comprise entre 1 octet et 20 Mio.",protected:"PDF protégé : retirez la protection avant le dépôt.",pages:"Ce PDF dépasse la limite de 250 pages (ou ne contient aucune page).",unreadable:"PDF illisible ou invalide : vérifiez le document avant de le déposer.",scan:"Ce PDF est scanné ou sans texte exploitable. Convertissez-le avec l’OCR iLovePDF, vérifiez les formules, puis déposez le PDF corrigé.",partial:"Extraction partielle : les pages lisibles sont utilisées pour les quiz. Les pages manquantes restent à corriger."},
 en:{failed:"Extraction failed — check the worker log",pending:"Extraction queued / in progress",after:"Automatic analysis after extraction",nonpdf:"This file is not a PDF. Convert it to PDF before selecting it.",size:"PDF size must be between 1 byte and 20 MiB.",protected:"Protected PDF: remove protection before uploading.",pages:"This PDF exceeds the 250-page limit (or contains no pages).",unreadable:"Unreadable or invalid PDF: check the document before uploading.",scan:"This PDF is scanned or has no usable text. Use iLovePDF OCR, check the equations, then upload the corrected PDF.",partial:"Partial extraction: readable pages are used for quizzes; missing pages still need correction."},
 ar:{failed:"فشل الاستخراج — تحقق من سجل العامل",pending:"الاستخراج في الانتظار أو قيد التنفيذ",after:"تحليل تلقائي بعد الاستخراج",nonpdf:"هذا الملف ليس PDF. حوّله إلى PDF قبل اختياره.",size:"يجب أن يكون حجم PDF بين بايت واحد و20 ميبي بايت.",protected:"ملف PDF محمي: أزل الحماية قبل الرفع.",pages:"يتجاوز الملف 250 صفحة أو لا يحتوي على صفحات.",unreadable:"ملف PDF غير صالح أو غير قابل للقراءة: تحقق منه قبل الرفع.",scan:"الملف ممسوح ضوئيًا أو لا يحتوي على نص قابل للاستخدام. استخدم OCR في iLovePDF وتحقق من المعادلات ثم ارفع الملف المصحح.",partial:"تستخدم الاختبارات الصفحات المقروءة فقط؛ الصفحات المفقودة تحتاج إلى تصحيح."},
} as const
export {extractionWords}
type FileNotice = "nonpdf"|"size"|"protected"|"pages"|"unreadable"
const conversion = {
 fr: {url:"https://www.ilovepdf.com/fr", label:"Convertir un document en PDF (iLovePDF)", hint:"Word, PowerPoint, Excel : convertissez votre fichier puis déposez le PDF obtenu. Nouvel onglet, service externe. Pour un document confidentiel, exportez en PDF sur votre ordinateur."},
 en: {url:"https://www.ilovepdf.com/", label:"Convert a document to PDF (iLovePDF)", hint:"Word, PowerPoint, Excel: convert your file, then upload the resulting PDF. New tab, external service. For confidential documents, export to PDF on your computer."},
 ar: {url:"https://www.ilovepdf.com/ar", label:"تحويل مستند إلى PDF (iLovePDF)", hint:"Word وPowerPoint وExcel: حوّل الملف ثم ارفع ملف PDF الناتج. خدمة خارجية في علامة تبويب جديدة. للمستندات السرية، صدّر إلى PDF على جهازك."},
} as const
const splitPdf = {
 fr: {url:"https://www.ilovepdf.com/fr/diviser_pdf", label:"Diviser un PDF volumineux (iLovePDF)", hint:"Maximum par PDF : 20 Mio, 250 pages et 1 000 000 de caractères extraits. Divisez votre cours par parties cohérentes (Tome 1, Tome 2…), puis déposez-les dans le même chapitre, un fichier à la fois. Service externe facultatif : ne transmettez que les documents autorisés ; pour un document confidentiel, utilisez un outil local."},
 en: {url:"https://www.ilovepdf.com/split_pdf", label:"Split a large PDF (iLovePDF)", hint:"Maximum per PDF: 20 MiB, 250 pages and 1,000,000 extracted characters. Split the course into coherent parts (Volume 1, Volume 2…), then upload them to the same chapter, one file at a time. Optional external service: upload only authorized documents; use an offline tool for confidential files."},
 ar: {url:"https://www.ilovepdf.com/ar/split_pdf", label:"تقسيم ملف PDF كبير (iLovePDF)", hint:"الحد لكل ملف: 20 ميبي بايت و250 صفحة ومليون حرف مستخرج. قسّم الدرس إلى أجزاء مترابطة (الجزء الأول، الجزء الثاني…) وارفعها في الفصل نفسه، ملفًا واحدًا في كل مرة. الخدمة الخارجية اختيارية: لا ترسل إلا الوثائق المسموح بها، واستخدم أداة محلية للملفات السرية."},
} as const
export const analysisWords = {
 fr: {PENDING:"En attente d’analyse", ANALYZING:"Analyse pédagogique en cours", READY:"Analyse terminée", FAILED:"Analyse à reprendre", BLOCKED:"Aucun texte exploitable", saved:"passages sauvegardés", consent:"Les PDF compatibles sont automatiquement analysés par Groq après le dépôt. Ne déposez que des documents autorisés à être transmis à ce service.", ocr:"Reconnaître le texte d’un PDF scanné (iLovePDF)", hint:"Après OCR, vérifiez notamment les équations et déposez le PDF corrigé. Service externe facultatif : utilisez un outil local pour les documents confidentiels.", stale:"Actualisation de l’état indisponible. Dernières informations affichées.", url:"https://www.ilovepdf.com/fr/ocr-pdf"},
 en: {PENDING:"Waiting for analysis", ANALYZING:"Analysis in progress / awaiting resumption", READY:"Analysis complete", FAILED:"Analysis failed — contact administration", BLOCKED:"Fix extraction before analysis", saved:"saved passages", consent:"Compatible PDFs are automatically analyzed by Groq after upload. Only upload documents authorized for transfer to this service.", ocr:"Recognize text in a scanned PDF (iLovePDF)", hint:"After OCR, check equations in particular and upload the corrected PDF. Optional external service: use a local tool for confidential documents.", stale:"Status refresh unavailable. Showing last known information.", url:"https://www.ilovepdf.com/ocr-pdf"},
 ar: {PENDING:"في انتظار التحليل", ANALYZING:"التحليل جارٍ أو بانتظار الاستئناف", READY:"اكتمل التحليل", FAILED:"فشل التحليل — تواصل مع الإدارة", BLOCKED:"صحّح استخراج النص قبل التحليل", saved:"مقاطع محفوظة", consent:"تحلل Groq ملفات PDF المتوافقة تلقائيًا بعد رفعها. ارفع فقط الوثائق المسموح بإرسالها إلى هذه الخدمة.", ocr:"التعرف على النص في ملف PDF ممسوح (iLovePDF)", hint:"بعد التعرف على النص، تحقق خصوصًا من المعادلات وارفع الملف المصحح. الخدمة الخارجية اختيارية: استخدم أداة محلية للوثائق السرية.", stale:"تعذر تحديث الحالة. تُعرض آخر معلومات متاحة.", url:"https://www.ilovepdf.com/ar/ocr-pdf"},
} as const
function isAnalysis(value: unknown): value is AnalysisStatus {
 if (!value || typeof value !== "object") return false
 const a = value as Record<string, unknown>
 return ["PENDING","ANALYZING","READY","FAILED","BLOCKED"].includes(String(a.state)) && typeof a.saved_passages === "number" && Number.isInteger(a.saved_passages) && a.saved_passages >= 0
}
export function isRow(value: unknown): value is DocumentRow {
 if (!value || typeof value !== "object") return false
 const d = value as Record<string, unknown>
 return typeof d.id === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(d.id) && typeof d.nom === "string" && typeof d.taille === "number" && ["PRET","PARTIEL","SCAN"].includes(String(d.extraction)) && (d.analysis === undefined || isAnalysis(d.analysis)) && (d.reserve === undefined || isReserve(d.reserve)) && (d.extraction_pending === undefined || (typeof d.extraction_pending === "boolean" && (!d.extraction_pending || d.extraction === "PARTIEL"))) && (d.extraction_failed === undefined || (typeof d.extraction_failed === "boolean" && (!d.extraction_failed || d.extraction === "PARTIEL"))) && !(d.extraction_pending && d.extraction_failed)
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
 const {locale}=useLanguage(); const t=words[locale]; const a=analysisWords[locale]; const x=extractionWords[locale]
 const [open,setOpen]=useState(standalone)
 const [localView,setLocalView]=useState<"library"|"upload">("library")
 const uploadView=role==="TEACHER"&&(view??localView)==="upload"
 const ui={fr:{upload:"Déposer un PDF",library:"Retour aux documents",heading:"Déposer un document pédagogique",ocr:"OCR"},en:{upload:"Upload a PDF",library:"Back to documents",heading:"Upload a course document",ocr:"OCR"},ar:{upload:"رفع ملف PDF",library:"العودة إلى الوثائق",heading:"رفع وثيقة تعليمية",ocr:"التعرف على النص"}}[locale]
 const [revision,setRevision]=useState(0)
 const [loaded,setLoaded]=useState<{revision:number;path:string;token:string;rows:DocumentRow[]|null}|null>(null)
 const [stale,setStale]=useState(false)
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
  let timer: ReturnType<typeof setTimeout> | undefined
  async function refresh() {
   try {
    const rows=await list(token,path,c.signal)
    if(!c.signal.aborted){setLoaded({revision,path,token,rows});setStale(false)}
   } catch {
    if(!c.signal.aborted){setStale(true);setLoaded(previous=>previous?.revision===revision&&previous.path===path&&previous.token===token?previous:{revision,path,token,rows:null})}
   } finally {
    if(!c.signal.aborted&&role==="TEACHER")timer=setTimeout(()=>void refresh(),10000)
   }
  }
  void refresh()
  return()=>{c.abort();if(timer!==undefined)clearTimeout(timer)}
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
 async function action(row:DocumentRow,kind:"view"|"download"|"remove"|"refill"|"renew") {
  if(operation.current)return
  if(kind==="remove"&&!window.confirm(t.confirm))return
  if(kind==="renew"&&!window.confirm("Ajouter 30 questions nouvelles par combinaison, sans effacer les anciennes ?"))return
  const popup=kind==="view"?window.open("about:blank","_blank"):null
  if(kind==="view"&&!popup){setNotice("error");return}
  if(popup)popup.opener=null
  const c=new AbortController();operation.current=c;setBusy(true);setNotice(null)
  try {
   const res=await fetch(base+path+row.id+((kind==="refill"||kind==="renew")?"/refill/":kind==="remove"?"/":"/file/"),{method:(kind==="refill"||kind==="renew")?"POST":kind==="remove"?"DELETE":"GET",headers:{Authorization:`Bearer ${token}`,...(kind==="renew"?{"Content-Type":"application/json"}:{})},...(kind==="renew"?{body:JSON.stringify({mode:"renew"})}:{}),signal:c.signal,cache:"no-store",redirect:"error"})
   if(!res.ok)throw Error("Request failed")
   if(kind==="refill"||kind==="renew"){if(!c.signal.aborted)setRevision(n=>n+1);return}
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
   {role==="TEACHER"&&view===undefined&&<div className="v8-header"><button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={()=>{setLocalView(uploadView?"library":"upload");setFile(null);setNotice(null);setFileNotice(null)}}>{uploadView?ui.library:ui.upload}</button></div>}
   {uploadView&&fileNotice&&<p role="alert">{x[fileNotice]}</p>}
   {uploadView&&<h3>{ui.heading}</h3>}
   {uploadView&&<p className="v8-hint">{a.consent}</p>}
   {uploadView&&<form onSubmit={upload}><label className="v8-field">{t.file}<input ref={input} type="file" accept="application/pdf,.pdf" disabled={busy} onChange={e=>selectFile(e.target.files?.[0]??null)}/></label><button type="submit" className="v8-primary v8-auto" disabled={busy||!file}>{busy?t.busy:t.add}</button></form>}
   {uploadView&&<div style={{marginBlock:"12px"}}><a href={conversion[locale].url} target="_blank" rel="noopener noreferrer" className="v8-secondary v8-auto" style={{display:"inline-block",textDecoration:"none",maxWidth:"100%",whiteSpace:"normal"}}>{conversion[locale].label} ↗</a><p className="v8-hint" style={{marginBlockStart:8}}>{conversion[locale].hint}</p></div>}
   {uploadView&&<div style={{marginBlock:"12px"}}><a href={splitPdf[locale].url} target="_blank" rel="noopener noreferrer" className="v8-secondary v8-auto" style={{display:"inline-block",textDecoration:"none",maxWidth:"100%",whiteSpace:"normal"}}>{splitPdf[locale].label} ↗</a><p className="v8-hint" style={{marginBlockStart:8}}>{splitPdf[locale].hint}</p></div>}
   {uploadView&&<div><a href={a.url} target="_blank" rel="noopener noreferrer" className="v8-secondary v8-auto">{a.ocr} ↗</a><p className="v8-hint">{a.hint}</p></div>}
   {!uploadView&&role==="TEACHER"&&stale&&rows&&<p role="status" className="v8-hint">{a.stale}</p>}
   {!uploadView&&(rows===undefined?<WorkspaceLoading label={t.loading} compact />:rows===null?<><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>setRevision(n=>n+1)}>{t.retry}</button></>:rows.length===0?<p>{t.empty}</p>:<ul>{rows.map(d=><li key={d.id} style={{paddingBlock:8}}><p><strong>{d.nom}</strong> · {(d.taille/1024/1024).toFixed(2)} MiB</p><p className="v8-hint">{d.extraction_pending?x.pending:d.extraction_failed?x.failed:t[d.extraction==="PRET"?"ready":d.extraction==="PARTIEL"?"partial":"scan"]}</p>{role==="TEACHER"&&d.analysis&&<div className="eq-analysis-card" data-state={d.analysis.state}><span className="eq-analysis-dot" aria-hidden="true"/><div><strong>Analyse IA · {d.extraction_pending?x.after:a[d.analysis.state]}</strong>{d.analysis.saved_passages>0&&<small>{d.analysis.saved_passages} {a.saved}</small>}</div></div>}{role==="TEACHER"&&d.reserve&&<><ReserveIndicator reserve={d.reserve}/>{d.analysis?.state==="READY"&&<div className="eq-refill-actions"><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"refill")}>+ Ajouter des questions</button><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"renew")}>Renouveler la réserve</button></div>}</>}{role==="TEACHER"&&!d.extraction_pending&&d.extraction!=="PRET"&&<div style={{marginBlock:"8px"}}><p role="status" className="eq-partial-note">{d.extraction_failed?x.failed:d.extraction==="SCAN"?x.scan:x.partial}</p>{!d.extraction_failed&&<><a href={a.url} target="_blank" rel="noopener noreferrer" className="v8-secondary v8-auto" style={{display:"inline-block",textDecoration:"none",maxWidth:"100%",whiteSpace:"normal"}}>{a.ocr} ↗</a><p className="v8-hint">{a.hint}</p></>}</div>}<div className="v8-actions"><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"view")}>{t.view}</button><button type="button" className="v8-secondary" disabled={busy} onClick={()=>void action(d,"download")}>{t.download}</button>{role==="TEACHER"&&<button type="button" className="v8-secondary eq-delete-chapter" disabled={busy} onClick={()=>void action(d,"remove")}>{t.remove}</button>}</div></li>)}</ul>)}
  </div>}
 </div>
}
