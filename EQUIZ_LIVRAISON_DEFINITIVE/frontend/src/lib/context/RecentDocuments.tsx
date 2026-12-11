"use client"

import { useEffect, useState } from "react"
import { useLanguage } from "./LanguageProvider"
import { analysisWords, extractionWords, isRow } from "./ChapterDocuments"
import type { DocumentRow } from "./ChapterDocuments"
import { ChoiceIcon } from "./QuizChoice"
import { WorkspaceLoading } from "./WorkspaceLoading"

type Summary={modules:number;chapters:number;documents:number;published_assignments:number}
function isSummary(v:unknown):v is Summary {return !!v&&typeof v==="object"&&["modules","chapters","documents","published_assignments"].every(k=>Number.isSafeInteger((v as Record<string,unknown>)[k])&&Number((v as Record<string,unknown>)[k])>=0)}
type RecentRow = DocumentRow & { module:string; chapter:string; created_at:string; analysis:NonNullable<DocumentRow["analysis"]> }
const base=(process.env.NEXT_PUBLIC_API_URL||"http://127.0.0.1:8000").replace(/\/+$/, "")+"/api/teacher/documents/recent/"
const labels={
 fr:{title:"Derniers documents déposés",hint:"Les cinq derniers PDF actifs, tous vos modules confondus.",doc:"Document",location:"Module / chapitre",date:"Date",deposit:"Dépôt",extraction:"Extraction",analysis:"Analyse IA",ok:"Déposé",PRET:"Complète",PARTIEL:"Partielle",SCAN:"Scan",empty:"Aucun dépôt récent.",loading:"Chargement…",error:"Historique indisponible.",stale:"Actualisation indisponible — dernières données affichées.",retry:"Réessayer"},
 en:{title:"Recently uploaded documents",hint:"Your five most recent active PDFs across all modules.",doc:"Document",location:"Module / chapter",date:"Date",deposit:"Upload",extraction:"Extraction",analysis:"AI analysis",ok:"Uploaded",PRET:"Complete",PARTIEL:"Partial",SCAN:"Scan",empty:"No recent uploads.",loading:"Loading…",error:"History unavailable.",stale:"Refresh unavailable — showing last known data.",retry:"Retry"},
 ar:{title:"آخر الوثائق المرفوعة",hint:"أحدث خمسة ملفات PDF نشطة في جميع وحداتك.",doc:"الوثيقة",location:"الوحدة / الفصل",date:"التاريخ",deposit:"الرفع",extraction:"الاستخراج",analysis:"تحليل الذكاء الاصطناعي",ok:"تم الرفع",PRET:"كامل",PARTIEL:"جزئي",SCAN:"مسح ضوئي",empty:"لا توجد ملفات حديثة.",loading:"جار التحميل…",error:"السجل غير متاح.",stale:"تعذر التحديث — تُعرض آخر البيانات المتاحة.",retry:"إعادة المحاولة"},
} as const
function isRecent(value:unknown):value is RecentRow {
 if(!isRow(value))return false
 const row=value as Partial<RecentRow>
 return typeof row.module==="string"&&typeof row.chapter==="string"&&typeof row.created_at==="string"&&Number.isFinite(Date.parse(row.created_at))&&!!row.analysis
}
export function RecentDocuments({token,revision=0}:{token:string;revision?:number}) {
 const {locale}=useLanguage(),t=labels[locale],a=analysisWords[locale],x=extractionWords[locale]
 const [loaded,setLoaded]=useState<{token:string;rows:RecentRow[]|null;stale:boolean;summary?:Summary}|null>(null)
 const [retry,setRetry]=useState(0)
 useEffect(()=>{
  const c=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined
  async function refresh(){
   try{
    const res=await fetch(base,{headers:{Authorization:`Bearer ${token}`},signal:c.signal,cache:"no-store",redirect:"error"})
    if(!res.ok)throw Error("Request failed")
    const body=await res.json()
    if(!Array.isArray(body.results)||body.results.length>5||!body.results.every(isRecent))throw Error("Invalid history")
    if(!c.signal.aborted)setLoaded({token,rows:body.results,stale:false,summary:isSummary(body.summary)?body.summary:undefined})
   }catch{if(!c.signal.aborted)setLoaded(prev=>({token,rows:prev?.token===token?prev.rows:null,stale:true,summary:prev?.token===token?prev.summary:undefined}))}
   finally{if(!c.signal.aborted)timer=setTimeout(()=>void refresh(),10000)}
  }
  void refresh();return()=>{c.abort();if(timer!==undefined)clearTimeout(timer)}
 },[token,revision,retry])
 const state=loaded?.token===token?loaded:null
 return <section className="eq-recent-workspace" aria-label={t.title}>
  {state?.summary&&<div className="eq-recent-metrics">{([[{fr:"Modules actifs",en:"Active modules",ar:"الوحدات النشطة"}[locale],state.summary.modules,"book"],[{fr:"Chapitres",en:"Chapters",ar:"الفصول"}[locale],state.summary.chapters,"folder"],[{fr:"Documents",en:"Documents",ar:"الوثائق"}[locale],state.summary.documents,"document"],[{fr:"Devoirs publiés",en:"Published assignments",ar:"الواجبات المنشورة"}[locale],state.summary.published_assignments,"assignment"]] as [string,number,string][]).map(([label,value,icon])=><article key={label}><span className="eq-hub-icon"><ChoiceIcon name={icon}/></span><div><strong>{value}</strong><span>{label}</span></div></article>)}</div>}
  <div className="eq-recent-card">
  <header className="eq-recent-heading"><div><h2>{t.title}</h2><p className="eq-muted">{t.hint}</p></div></header>
  {!state?<WorkspaceLoading label={t.loading} compact/>:state.rows===null?<><p role="alert">{t.error}</p><button type="button" className="v8-secondary" onClick={()=>setRetry(n=>n+1)}>{t.retry}</button></>:<>
   {state.stale&&<p role="status" className="v8-hint">{t.stale}</p>}
   {!state.rows.length?<div className="eq-empty-state"><span className="eq-hub-icon"><ChoiceIcon name="document"/></span><h3>{t.empty}</h3></div>:<div className="eq-user-table eq-recent-table" style={{overflowX:"auto"}}><table><thead><tr>{[t.doc,t.location,t.date,t.deposit,t.extraction,t.analysis].map(x=><th key={x} scope="col">{x}</th>)}</tr></thead><tbody>{state.rows.map(d=><tr key={d.id}>
    <td><div className="eq-recent-file"><span className="eq-hub-icon"><ChoiceIcon name="document"/></span><strong>{d.nom}</strong></div></td><td><strong>{d.module}</strong><br/><small>{d.chapter}</small></td><td><time dateTime={d.created_at}>{new Date(d.created_at).toLocaleString(locale,{dateStyle:"short",timeStyle:"short"})}</time></td><td><span className="eq-doc-chip" data-state="ready">{t.ok}</span></td><td><span className="eq-doc-chip" data-state={d.extraction_pending||d.extraction_failed?"waiting":d.extraction==="PRET"?"ready":"warning"}>{d.extraction_pending?x.pending:d.extraction_failed?x.failed:t[d.extraction]}</span></td><td><div className="eq-recent-status"><span className="eq-doc-chip" data-state={d.analysis.state==="READY"&&!d.extraction_pending?"ready":"waiting"}>{d.extraction_pending?x.after:a[d.analysis.state]}</span>{d.reserve&&<div className="eq-recent-reserve"><div><span>{d.reserve.state==="READY"?(locale==="fr"?"Réserve prête":locale==="en"?"Reserve ready":"المخزون جاهز"):d.reserve.state==="QUOTA_WAIT"?"Attente de quota":d.reserve.state==="RETRY_SCHEDULED"?"Reprise planifiée":d.reserve.state==="INSUFFICIENT"?"Réserve insuffisante":locale==="fr"?"Remplissage en cours":locale==="en"?"Filling reserve":"جار ملء المخزون"}</span><strong>{(d.reserve.target_count!==undefined?d.reserve.filled_count??Math.min(d.reserve.validated_count,d.reserve.target_count):d.reserve.validated_count)}{d.reserve.target_count!==undefined?` / ${d.reserve.target_count}`:""}</strong></div>{!!d.reserve.target_count&&<progress aria-label={locale==="fr"?"Progression de la réserve":locale==="en"?"Reserve progress":"تقدم المخزون"} max={d.reserve.target_count} value={Math.min(d.reserve.filled_count??d.reserve.validated_count,d.reserve.target_count)}/>}</div>}</div>{d.extraction==="SCAN"&&<><br/><a href={a.url} target="_blank" rel="noopener noreferrer">{a.ocr} ↗</a></>}</td>
   </tr>)}</tbody></table></div>}
  </>}
  </div>
 </section>
}
