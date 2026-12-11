"use client"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { openQuiz, type QuizConfig } from "./quiz-launch"
import { useRouter } from "next/navigation"
import { generationCopy } from "./quiz-generation"
import { OrientationPicker } from "./QuizOrientations"
import { QuizChoice, QuizStep } from "./QuizChoice"
import { WorkspaceLoading } from "./WorkspaceLoading"

const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const words = {
 fr:{title:"Configurer un quiz",module:"1. Module",choose:"Choisissez un module",sources:"2. Chapitres et documents",loading:"Chargement…",failed:"Impossible de charger ou de vérifier la configuration. Réessayez.",retry:"Réessayer",empty:"Aucun module accessible.",noSources:"Aucun document disponible pour le quiz.",processing:"En cours de traitement",unavailable:"Indisponible pour les quiz",refresh:"Actualiser",scan:"Scan sans texte — non sélectionnable",partial:"Extraction partielle",ready:"Texte extrait",selectAll:"Sélectionner les PDF disponibles du chapitre",docs:"Documents",chapters:"Chapitres",questions:"Questions",partialWarning:"Seules les pages contenant du texte pourront servir de source.",limit:"100 documents au maximum par configuration.",invalidSource:"Une source n'est plus autorisée. Actualisez la sélection."},
 en:{title:"Configure a quiz",module:"1. Module",choose:"Choose a module",sources:"2. Chapters and documents",loading:"Loading…",failed:"Unable to load or validate the configuration. Try again.",retry:"Retry",empty:"No accessible modules.",noSources:"No documents available for quizzes.",processing:"Processing",unavailable:"Unavailable for quizzes",refresh:"Refresh",scan:"Scan without text — unavailable",partial:"Partial extraction",ready:"Text extracted",selectAll:"Select available chapter PDFs",docs:"Documents",chapters:"Chapters",questions:"Questions",partialWarning:"Only pages containing text can be used as sources.",limit:"Maximum 100 documents per configuration.",invalidSource:"A source is no longer allowed. Refresh the selection."},
 ar:{title:"إعداد اختبار",module:"١. الوحدة",choose:"اختر وحدة",sources:"٢. الفصول والوثائق",loading:"جار التحميل…",failed:"تعذر تحميل الإعداد أو التحقق منه. أعد المحاولة.",retry:"إعادة المحاولة",empty:"لا توجد وحدات متاحة.",noSources:"لا توجد وثائق متاحة للاختبارات.",processing:"قيد المعالجة",unavailable:"غير متاح للاختبارات",refresh:"تحديث",scan:"ملف ممسوح بلا نص — غير متاح",partial:"استخراج جزئي",ready:"تم استخراج النص",selectAll:"اختيار ملفات الفصل المتاحة",docs:"الوثائق",chapters:"الفصول",questions:"الأسئلة",partialWarning:"يمكن استعمال الصفحات التي تحتوي على نص فقط.",limit:"الحد الأقصى 100 وثيقة لكل إعداد.",invalidSource:"لم يعد أحد المصادر مسموحا. حدّث الاختيار."},
} as const
// Presentation follows S04 of the immutable V8 prototype; D1 rules stay unchanged.
const presentation = {
 fr:{intro:"Sélectionnez un module et les supports que vous souhaitez réviser.",sourceHint:"Choisissez les supports à utiliser pour votre quiz.",summary:"Récapitulatif",plan:"Répartition prévue"},
 en:{intro:"Select a module and the materials you want to review.",sourceHint:"Choose the materials to use for your quiz.",summary:"Summary",plan:"Planned distribution"},
 ar:{intro:"اختر الوحدة والوثائق التي تريد مراجعتها.",sourceHint:"اختر الوثائق التي ستستخدم في الاختبار.",summary:"ملخص",plan:"التوزيع المتوقع"},
} as const
type Module = {id:string;titre:string;code:string;icone?:string}
type Doc = {reserve?:Record<string,{unseen:number;available:number}>;id:string;nom:string;analysis_ready:boolean;analysis_state:"READY"|"PROCESSING"|"UNAVAILABLE";extraction:"PRET"|"PARTIEL"|"SCAN"}
function selectable(d:Doc){return d.extraction!=="SCAN"&&d.analysis_ready&&d.analysis_state==="READY"}
type Options = {module:string;orientations?:string[];chapters:{id:string;titre:string;documents:Doc[]}[]}
function record(v: unknown): v is Record<string,unknown> {return typeof v === "object" && v !== null && !Array.isArray(v)}
function moduleRow(v: unknown): v is Module {return record(v) && typeof v.id === "string" && typeof v.titre === "string" && typeof v.code === "string" && (v.icone === undefined || typeof v.icone === "string")}
function isOptions(v:unknown):v is Options {
 return record(v) && typeof v.module==="string" && (v.orientations===undefined||(Array.isArray(v.orientations)&&v.orientations.every(o=>typeof o==="string"))) && Array.isArray(v.chapters) && v.chapters.every(c=>record(c)&&typeof c.id==="string"&&typeof c.titre==="string"&&Array.isArray(c.documents)&&c.documents.every(d=>record(d)&&typeof d.id==="string"&&typeof d.nom==="string"&&typeof d.analysis_ready==="boolean"&&(d.analysis_state==="READY"||d.analysis_state==="PROCESSING"||d.analysis_state==="UNAVAILABLE")&&(d.extraction==="PRET"||d.extraction==="PARTIEL"||d.extraction==="SCAN")))
}
async function api(token:string,path:string,signal:AbortSignal):Promise<unknown>{
 const response=await fetch(base+path,{headers:{Authorization:`Bearer ${token}`,Accept:"application/json"},signal,cache:"no-store",redirect:"error"})
 if (!response.ok) {
  throw Error("options")
 }
 return response.json()
}
async function loadModules(token:string,signal:AbortSignal){
 const all:Module[]=[]
 for(let page=1;page<=10000;page++){
  const v=await api(token,`student/modules/?page=${page}`,signal)
  if(!record(v)||v.page!==page||typeof v.has_next!=="boolean"||!Array.isArray(v.results)||!v.results.every(moduleRow)) throw Error("page")
  all.push(...v.results)
  if(!v.has_next)return all
 }
 throw Error("page limit")
}
export function QuizWorkspace({token,owner,initialConfig,onLaunch,active=true}:{token:string;owner:string;initialConfig?:QuizConfig|null;onLaunch?:(launch:string)=>void;active?:boolean}){
 const {locale}=useLanguage(), w=words[locale], view=presentation[locale]
 const [modules,setModules]=useState<Module[]|null>(null)
 const [module,setModule]=useState(initialConfig?.module??"")
 const [error,setError]=useState(false)
 const [revision,setRevision]=useState(0)
 useEffect(()=>{
  const controller=new AbortController()
  loadModules(token,controller.signal).then(rows=>{if(!controller.signal.aborted){setModules(rows);setError(false);setModule(old=>rows.some(row=>row.id===old)?old:"")}}).catch(()=>{if(!controller.signal.aborted)setError(true)})
  return ()=>controller.abort()
 },[token,revision])
 return <section className="eq-quiz eq-quiz-config">
  <header className="eq-quiz-heading"><h2>{w.title}</h2><p>{view.intro}</p></header>
  {error?<div className="eq-quiz-note" role="alert">{w.failed} <button type="button" className="eq-user-secondary" onClick={()=>{setError(false);setModules(null);setModule("");setRevision(n=>n+1)}}>{w.retry}</button></div>:modules===null?<WorkspaceLoading label={w.loading} compact />:modules.length===0?<p className="eq-quiz-note">{w.empty}</p>:<>
   <QuizStep number={1} title={locale==="fr"?"Module":locale==="en"?"Module":"الوحدة"} description={w.choose}><div className="eq-choice-grid eq-module-picker">{modules.map(m=><QuizChoice key={m.id} label={m.titre} selected={module===m.id} onClick={()=>setModule(m.id)}>{m.icone||"📘"}</QuizChoice>)}</div></QuizStep>
   {module&&<QuizOptions key={module} token={token} module={module} owner={owner} onLaunch={onLaunch} active={active} initialConfig={initialConfig?.module===module&&initialConfig.response_format==="single"?initialConfig:null}/>}
  </>}
 </section>
}
function QuizOptions({token,module,owner,initialConfig,onLaunch,active}:{token:string;module:string;owner:string;initialConfig?:QuizConfig|null;onLaunch?:(launch:string)=>void;active:boolean}){
 const router=useRouter()
 const {locale}=useLanguage(),w=words[locale],view=presentation[locale]
 const [options,setOptions]=useState<Options|null>(null)
 const [docs,setDocs]=useState<string[]>(initialConfig?.documents??[])
 const [difficulty,setDifficulty]=useState(initialConfig?.difficulty??"medium")
 const [count,setCount]=useState(initialConfig?.count??10)
 const [orientations,setOrientations]=useState<string[]>(initialConfig?.orientations??[])
 const [error,setError]=useState("")
 const [revision,setRevision]=useState(0)
 const [opened,setOpened]=useState(false)
 const lastClick=useRef(0)
 // The configuration stays mounted during generation. Re-enable on return.
 useEffect(()=>{if(!active)return;const timer=window.setTimeout(()=>setOpened(false),0);return ()=>window.clearTimeout(timer)},[active])
 useEffect(()=>{
  const controller=new AbortController()
  api(token,`student/quiz/options/${encodeURIComponent(module)}/`,controller.signal).then(v=>{if(!isOptions(v)||v.module!==module)throw Error("options");if(!controller.signal.aborted){setOptions(v);setOrientations(old=>{const allowed=v.orientations??["knowledge"];const kept=old.filter(o=>allowed.includes(o));return kept.length?kept:allowed.slice(0,1)});setDocs(old=>old.filter(id=>v.chapters.some(c=>c.documents.some(d=>d.id===id&&selectable(d)))))}}).catch(()=>{if(!controller.signal.aborted)setError("request")})
  return ()=>controller.abort()
 },[token,module,revision])
 function changed(){setError("");setOpened(false)}
 function toggle(id:string,checked:boolean,setter:typeof setDocs){changed();setter(old=>checked?[...new Set([...old,id])]:old.filter(v=>v!==id))}
 const chapters=options?.chapters.filter(c=>c.documents.some(d=>docs.includes(d.id))).map(c=>c.id)??[]
 const valid=!!options&&orientations.length>0&&orientations.length<=count&&docs.length>0&&docs.length<=100&&docs.every(id=>options.chapters.some(c=>c.documents.some(d=>d.id===id&&selectable(d))))
 const copy=generationCopy[locale]
 function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault()
  if (!valid || opened || Date.now()-lastClick.current<700) return
  const launched=openQuiz(owner,{response_format:"single",module,chapters,documents:docs,orientations,difficulty,count,language:"fr"},path=>{if(onLaunch){onLaunch(path.split("launch=")[1])}else{router.push(path)}})
  if (launched) lastClick.current=Date.now()
  setOpened(launched)
  setError(launched ? "" : "blocked")
 }
 function retry(){setOptions(null);setDocs([]);setError("");setRevision(n=>n+1)}
 if(!options)return error?<div role="alert">{w.failed} <button type="button" className="eq-user-secondary" onClick={retry}>{w.retry}</button></div>:<WorkspaceLoading label={w.loading} />
 return <form onSubmit={submit} className="eq-quiz-form">
  <fieldset className="eq-quiz-form" disabled={opened}>
   <QuizStep number={2} title={locale==="fr"?"Chapitres et documents":locale==="en"?"Chapters and documents":"الفصول والوثائق"} description={view.sourceHint}>
    {<button type="button" className="eq-user-secondary" onClick={()=>{changed();setRevision(n=>n+1)}}>{w.refresh}</button>}
    {error==="request"&&<p role="status" className="eq-quiz-note">{w.failed}</p>}
    {!options.chapters.some(c=>c.documents.some(d=>selectable(d)))&&<p className="eq-quiz-note">{w.noSources}</p>}
    <div className="eq-quiz-chapters">
    {options.chapters.map(c=>{const ids=c.documents.filter(selectable).map(d=>d.id);return <fieldset key={c.id} className="eq-quiz-chapter"><legend><span aria-hidden="true">📁 </span>{c.titre}</legend>
      {ids.length>0&&<label className="eq-quiz-all"><input type="checkbox" checked={ids.every(id=>docs.includes(id))} onChange={e=>{changed();const checked=e.target.checked;setDocs(old=>checked?[...new Set([...old,...ids])]:old.filter(id=>!ids.includes(id)))}}/>{w.selectAll}</label>}
      {c.documents.map(d=><label key={d.id} className="eq-quiz-row" data-selected={docs.includes(d.id)} data-disabled={!selectable(d)}><input type="checkbox" disabled={!selectable(d)} checked={selectable(d)&&docs.includes(d.id)} onChange={e=>{if(selectable(d))toggle(d.id,e.target.checked,setDocs)}}/><span aria-hidden="true" className="eq-quiz-file-icon">📄</span><span className="eq-quiz-doc"><strong>{d.nom}</strong>{d.extraction==="PARTIEL"&&selectable(d)&&<small className="eq-partial-note">Couverture partielle du cours</small>}<small>{selectable(d)?(locale==="fr"?"Analyse terminée":locale==="en"?"Analysis complete":"اكتمل التحليل"):d.analysis_state==="PROCESSING"?`◷ ${w.processing}`:w.unavailable}</small></span></label>)}
     </fieldset>})}
    </div>
    {docs.length>100&&<p role="alert" className="eq-quiz-note">{w.limit}</p>}
   </QuizStep>
   <QuizStep number={3} title="Orientations pédagogiques" description="Sélectionnez les compétences que vous souhaitez travailler."><OrientationPicker hideLegend allowed={options.orientations??["knowledge"]} value={orientations} onChange={v=>{changed();setOrientations(v)}}/>{orientations.length>count&&<p role="alert" className="eq-quiz-note">Choisissez moins d’orientations ou augmentez le nombre de questions.</p>}</QuizStep>
   <QuizStep number={4} title="Difficulté"><div className="eq-choice-grid eq-choice-three">{[{id:"easy",title:"Facile",detail:"Consolider les bases"},{id:"medium",title:"Intermédiaire",detail:"Appliquer ses acquis"},{id:"hard",title:"Difficile",detail:"Approfondir le raisonnement"}].map(d=><QuizChoice key={d.id} label={d.title} detail={d.detail} icon={d.id} selected={difficulty===d.id} onClick={()=>{changed();setDifficulty(d.id)}}/>)}</div></QuizStep>
   <QuizStep number={5} title="Nombre de questions"><div className="eq-number-grid">{[5,10,15,20].map(n=><button type="button" className="eq-number-option" aria-pressed={count===n} key={n} onClick={()=>{changed();setCount(n)}}><strong>{n}</strong><span>questions</span></button>)}</div></QuizStep>
   <aside className="eq-config-summary"><div><strong>Votre entraînement</strong><p>{docs.length} document{docs.length!==1?"s":""} · {chapters.length} chapitre{chapters.length!==1?"s":""} · {orientations.length} orientation{orientations.length!==1?"s":""} · {count} questions</p></div><span>Les questions manquantes seront préparées en priorité.</span></aside>
   <div className="eq-quiz-action"><button className="eq-user-primary w-full justify-center" style={{width:"100%"}} type="submit" disabled={!valid||opened}>{opened?copy.opened:copy.start}</button></div>
  </fieldset>
  {error==="blocked"&&<p role="alert" className="eq-quiz-note">{copy.blocked}</p>}
 </form>
}
