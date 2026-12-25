"use client"
import { EqSelect } from "@/components/ui/EqSelect"
import {useEffect,useState} from "react"
import type {FormEvent} from "react"
import {useLanguage} from "./LanguageProvider"
import {WorkspaceLoading} from "./WorkspaceLoading"
import {Popup} from "./Popup"
import {ChoiceIcon} from "./QuizChoice"
import {QuizMathText} from "./QuizMathText"

const labels={
 fr:{stats:"Statistiques",progress:"Ma progression",reports:"Signalements",all:"Tous",module:"Module",chapter:"Chapitre",from:"Du",to:"Au",quizzes:"Quiz terminés",average:"Moyenne /20",moduleAverage:"Moyenne du module /20",chapterAverage:"Moyenne du chapitre /20",allModules:"Tous les modules",moduleHint:"Choisissez un module pour consulter ses notes, son évolution et ses chapitres.",best:"Meilleure note",last:"Dernière note",rate:"Réussite aux questions",correct:"Bonnes réponses",total:"Questions traitées",activity:"Évolution des résultats",chapters:"Résultats par chapitre",modules:"Résultats par module",history:"Historique",students:"Classement privé — entraînement",active:"Étudiants actifs",roster:"Étudiants concernés",name:"Étudiant",rank:"Rang",search:"Rechercher",detail:"Voir les résultats",back:"Retour",correction:"Correction",empty:"Aucun résultat pour cette sélection",loading:"Chargement…",error:"Impossible de charger ou d'enregistrer. Réessayez.",refresh:"Actualiser",report:"Signaler",technical:"Signaler un problème technique",comment:"Description",optional:"Précision facultative",send:"Envoyer",sent:"Signalement enregistré",mine:"Mes signalements",status:"État",adminComment:"Réponse de l'administrateur",save:"Enregistrer",reporter:"Auteur",source:"Source",answer:"Réponse officielle",previous:"Précédent",next:"Suivant",selectModule:"Sélectionnez un module",choose:"Choisir",question:"Question",attempt:"Tentative",privateHint:"Les quiz peuvent différer : ce classement n'est pas une note officielle.",distribution:"Répartition des moyennes",volume:"Activité par jour",filterHint:"Filtrer par chapitre calcule la note sur les seules questions de ce chapitre."},
 en:{stats:"Statistics",progress:"My progress",reports:"Reports",all:"All",module:"Module",chapter:"Chapter",from:"From",to:"To",quizzes:"Completed quizzes",average:"Average /20",moduleAverage:"Module average /20",chapterAverage:"Chapter average /20",allModules:"All modules",moduleHint:"Select a module to see its scores, progress and chapters.",best:"Best score",last:"Latest score",rate:"Correct answer rate",correct:"Correct answers",total:"Questions answered",activity:"Score history",chapters:"Results by chapter",modules:"Results by module",history:"History",students:"Private practice ranking",active:"Active students",roster:"Students concerned",name:"Student",rank:"Rank",search:"Search",detail:"View results",back:"Back",correction:"Correction",empty:"Insufficient data",loading:"Loading…",error:"Could not load or save. Please try again.",refresh:"Refresh",report:"Report",technical:"Report a technical issue",comment:"Description",optional:"Optional details",send:"Send",sent:"Report saved",mine:"My reports",status:"Status",adminComment:"Administrator response",save:"Save",reporter:"Reporter",source:"Source",answer:"Official answer",previous:"Previous",next:"Next",selectModule:"Select a module",choose:"Choose",question:"Question",attempt:"Attempt",privateHint:"Quizzes may differ; this ranking is not an official grade.",distribution:"Average score distribution",volume:"Daily activity",filterHint:"Chapter filters calculate scores only from questions in that chapter."},
 ar:{stats:"الإحصائيات",progress:"تقدمي",reports:"البلاغات",all:"الكل",module:"الوحدة",chapter:"الفصل",from:"من",to:"إلى",quizzes:"الاختبارات المكتملة",average:"المعدل /20",moduleAverage:"معدل الوحدة /20",chapterAverage:"معدل الفصل /20",allModules:"كل الوحدات",moduleHint:"اختر وحدة للاطلاع على درجاتها وتقدمك وفصولها.",best:"أفضل درجة",last:"آخر درجة",rate:"نسبة الإجابات الصحيحة",correct:"الإجابات الصحيحة",total:"الأسئلة",activity:"تطور النتائج",chapters:"نتائج الفصول",modules:"نتائج الوحدات",history:"السجل",students:"ترتيب تدريبي خاص",active:"الطلاب النشطون",roster:"الطلاب المعنيون",name:"الطالب",rank:"الترتيب",search:"بحث",detail:"عرض النتائج",back:"رجوع",correction:"التصحيح",empty:"بيانات غير كافية",loading:"جار التحميل…",error:"تعذر التحميل أو الحفظ. أعد المحاولة.",refresh:"تحديث",report:"إبلاغ",technical:"الإبلاغ عن مشكلة تقنية",comment:"الوصف",optional:"تفاصيل اختيارية",send:"إرسال",sent:"تم تسجيل البلاغ",mine:"بلاغاتي",status:"الحالة",adminComment:"رد الإدارة",save:"حفظ",reporter:"المبلّغ",source:"المصدر",answer:"الإجابة الرسمية",previous:"السابق",next:"التالي",selectModule:"اختر وحدة",choose:"اختيار",question:"السؤال",attempt:"المحاولة",privateHint:"قد تختلف الاختبارات؛ هذا الترتيب ليس درجة رسمية.",distribution:"توزيع المعدلات",volume:"النشاط اليومي",filterHint:"عند اختيار فصل تُحسب الدرجة من أسئلة ذلك الفصل فقط."}
} as const
const reasons={PEDAGOGICAL:["Problème pédagogique","Pedagogical issue","مشكلة تعليمية"],REPETITION:["Questions répétitives","Repeated questions","أسئلة متكررة"],ANSWER:["Réponse incorrecte","Incorrect answer","إجابة خاطئة"],AMBIGUITY:["Énoncé ambigu","Ambiguous question","سؤال ملتبس"],NOTATION:["Notation incorrecte","Notation issue","خطأ في الترميز"],MULTIPLE:["Plusieurs réponses correctes","Multiple correct answers","عدة إجابات صحيحة"],SOURCE:["Hors du cours","Outside course material","خارج المقرر"],EXPLANATION:["Explication incorrecte","Incorrect explanation","شرح خاطئ"],TECHNICAL:["Problème technique","Technical issue","مشكلة تقنية"],OTHER:["Autre","Other","أخرى"]} as const
const statuses={NEW:["Nouveau","New","جديد"],IN_PROGRESS:["En cours","In progress","قيد المعالجة"],RESOLVED:["Résolu","Resolved","تم الحل"],DISMISSED:["Non justifié","Dismissed","غير مبرر"]} as const
const langIndex={fr:0,en:1,ar:2} as const
const base=(process.env.NEXT_PUBLIC_API_URL||"http://127.0.0.1:8000").replace(/\/+$/,"")+"/api/"
async function api<T>(token:string,path:string,method="GET",body?:object,signal?:AbortSignal):Promise<T>{
 const r=await fetch(base+path,{method,headers:{Authorization:`Bearer ${token}`,Accept:"application/json",...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{}),cache:"no-store",redirect:"error",signal}); if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json()
}
type Opt={id:string;title:string}
type Point={id:string;module:string;date:string;score:number;correct:number;total:number}
type Chapter=Opt&{correct:number;total:number;rate:number}
type Mod=Opt&{average:number;correct:number;total:number;quizzes:number}
type Student={id:string;name:string;rank:number|null;average:number|null;last:number|null;quizzes:number}
type EvaluationQuestion={stem:string;chapter:string;correct:number;total:number}
type Evaluation={
 submitted:number;average:number|null;questions:EvaluationQuestion[];
 copies:{id:string;student:string;assignment:string;submitted_at:string;correct:number;total:number;score:number}[]
}
type Stats={evaluation?:Evaluation;chapter_options?:Chapter[];available_modules?:Opt[];quizzes?:number;average?:number|null;best?:number|null;last?:number|null;correct?:number;total?:number;rate?:number|null;history?:Point[];chapters?:Chapter[];orientations?:Chapter[];assignment_orientations?:Chapter[];modules?:Mod[];students?:Student[];active_students?:number;roster_count?:number;activity?:{date:string;count:number}[];distribution?:{label:string;count:number}[]}
type Question={stem:string;choices:string[];correct:string[];explanations:string[];source?:{chapter_title?:string;name?:string;page?:number;excerpt?:string}}
type Report={id:string;reason:keyof typeof reasons;status:keyof typeof statuses;comment:string;admin_comment:string;created_at:string;resolved_at:string|null;module:string|null;question_index:number|null;question?:Question;reporter?:{name:string;role:string};attempt_id?:string}
type ReportList={results:Report[];has_next:boolean;counts?:Partial<Record<keyof typeof statuses,number>>}
const number=(n:number|null|undefined)=>n==null?"—":String(Math.round(n*100)/100)
export function ReportForm({token,attemptId,index,onSaved}:{token:string;attemptId?:string;index?:number;onSaved?:()=>void}){
 const {locale}=useLanguage(),w=labels[locale],l=langIndex[locale];const [open,setOpen]=useState(!attemptId),[reason,setReason]=useState<keyof typeof reasons>(attemptId?"AMBIGUITY":"TECHNICAL"),[comment,setComment]=useState(""),[busy,setBusy]=useState(false),[state,setState]=useState("")
 async function submit(e:FormEvent){e.preventDefault();if(busy)return;setBusy(true);setState("");try{await api(token,"reports/","POST",{reason:reason==="REPETITION"?"OTHER":reason,comment:reason==="REPETITION"?("Questions répétitives : "+comment).slice(0,2000):comment,...(attemptId?{attempt_id:attemptId,question_index:index}:{})});setState("ok");setComment("");onSaved?.()}catch{setState("error")}finally{setBusy(false)}}
 return <div className="space-y-2">{attemptId&&<button type="button" className="eq-user-secondary" onClick={()=>setOpen(v=>!v)}>{w.report}</button>}{open&&<form className="eq-report-form" onSubmit={submit}><label className="eq-report-field"><span>{reportCopy[locale].type}</span><EqSelect className="eq-user-secondary w-full" value={reason} onChange={e=>{setReason(e.target.value as keyof typeof reasons);setState("")}}>{Object.entries(reasons).filter(([k])=>attemptId?k!=="TECHNICAL"&&k!=="PEDAGOGICAL":k==="TECHNICAL"||k==="OTHER").map(([k,v])=><option key={k} value={k}>{v[l]}</option>)}</EqSelect></label><textarea className="w-full rounded-lg border border-[var(--eq-border)] bg-transparent p-2" aria-label={w.comment} placeholder={attemptId?w.optional:w.comment} rows={2} maxLength={2000} required={!attemptId} value={comment} onChange={e=>{setComment(e.target.value);setState("")}}/><button type="submit" className="eq-user-primary" disabled={busy||(!attemptId&&!comment.trim())}>{w.send}</button></form>}{state&&<Popup error={state==="error"} onClose={()=>setState("")}>{state==="ok"?w.sent:w.error}</Popup>}</div>
}
const reportCopy={fr:{title:"Signaler un problème",type:"Type de problème",teacher:"Destinataire : enseignant du module",admin:"Destinataire : administration",chooseModule:"Sélectionnez le module concerné",noModules:"Aucun module disponible.",description:"Décrivez le problème rencontré…",retry:"Réessayer"},en:{title:"Report an issue",type:"Issue type",teacher:"Recipient: module teacher",admin:"Recipient: administration",chooseModule:"Select the relevant module",noModules:"No modules available.",description:"Describe the issue…",retry:"Retry"},ar:{title:"الإبلاغ عن مشكلة",type:"نوع المشكلة",teacher:"المستلم: مدرس الوحدة",admin:"المستلم: الإدارة",chooseModule:"اختر الوحدة المعنية",noModules:"لا توجد وحدات متاحة.",description:"صف المشكلة…",retry:"إعادة المحاولة"}} as const
export function StudentReportForm({token,onSaved}:{token:string;onSaved:()=>void}){
 const {locale}=useLanguage(),w=labels[locale],c=reportCopy[locale],l=langIndex[locale];
 const [reason,setReason]=useState<"TECHNICAL"|"PEDAGOGICAL">("TECHNICAL"),[moduleId,setModuleId]=useState(""),[modules,setModules]=useState<{id:string;titre:string}[]|null>(null),[moduleError,setModuleError]=useState(false),[revision,setRevision]=useState(0),[comment,setComment]=useState(""),[busy,setBusy]=useState(false),[state,setState]=useState("");
 useEffect(()=>{if(reason!=="PEDAGOGICAL")return;const controller=new AbortController();setModules(null);setModuleError(false);async function load(){try{const result:{id:string;titre:string}[]=[];for(let page=1;;page++){const value=await api<{results:{id:string;titre:string}[];has_next:boolean}>(token,`student/modules/?page=${page}`,"GET",undefined,controller.signal);result.push(...value.results);if(!value.has_next)break;if(page>=10000)throw Error("Pagination")};if(!controller.signal.aborted)setModules(result)}catch{if(!controller.signal.aborted)setModuleError(true)}}void load();return()=>controller.abort()},[token,reason,revision]);
 const validModule=reason==="TECHNICAL"||!!modules?.some(m=>m.id===moduleId);
 async function submit(e:FormEvent){e.preventDefault();if(busy||!comment.trim()||!validModule)return;setBusy(true);setState("");try{await api(token,"reports/","POST",{reason,comment,...(reason==="PEDAGOGICAL"?{module_id:moduleId}:{})});setComment("");setState("ok");onSaved()}catch{setState("error")}finally{setBusy(false)}}
 return <form className="eq-report-form" onSubmit={submit}><label>{c.type}<EqSelect className="eq-user-secondary" disabled={busy} value={reason} onChange={e=>{setReason(e.target.value as typeof reason);setModuleId("");setState("")}}><option value="TECHNICAL">{reasons.TECHNICAL[l]}</option><option value="PEDAGOGICAL">{reasons.PEDAGOGICAL[l]}</option></EqSelect></label><p className="eq-muted">{reason==="TECHNICAL"?c.admin:c.teacher}</p>{reason==="PEDAGOGICAL"&&(moduleError?<p role="alert">{w.error} <button type="button" className="eq-user-secondary" onClick={()=>setRevision(x=>x+1)}>{c.retry}</button></p>:modules===null?<WorkspaceLoading label={w.loading} compact/>:<label>{w.module}<EqSelect required className="eq-user-secondary" disabled={busy||!modules.length} value={moduleId} onChange={e=>setModuleId(e.target.value)}><option value="">{modules.length?c.chooseModule:c.noModules}</option>{modules.map(m=><option key={m.id} value={m.id}>{m.titre}</option>)}</EqSelect></label>)}<label>{w.comment}<textarea className="w-full rounded-lg border border-[var(--eq-border)] bg-transparent p-2" placeholder={c.description} required maxLength={2000} rows={4} disabled={busy} value={comment} onChange={e=>{setComment(e.target.value);setState("")}}/></label><button type="submit" className="eq-user-primary" disabled={busy||!comment.trim()||!validModule}>{w.send}</button>{state&&<Popup error={state==="error"} onClose={()=>setState("")}>{state==="ok"?w.sent:w.error}</Popup>}</form>
}
const chartCopy={fr:{correct:"Correctes",incorrect:"Incorrectes",attempts:"Dernières tentatives (ordre chronologique)",mean:"Moyenne affichée",day:"Jours avec activité",count:"Effectif",sample:"Nombre de questions",noData:"Aucune donnée sur cette période"},en:{correct:"Correct",incorrect:"Incorrect",attempts:"Latest attempts (chronological order)",mean:"Displayed average",day:"Days with activity",count:"Count",sample:"Number of questions",noData:"No data for this period"},ar:{correct:"صحيحة",incorrect:"خاطئة",attempts:"آخر المحاولات بالترتيب الزمني",mean:"المعدل المعروض",day:"أيام النشاط",count:"العدد",sample:"عدد الأسئلة",noData:"لا توجد بيانات في هذه الفترة"}} as const
function Bars({items}:{items:{title:string;value:number;detail:string}[]}){return <div className="eq-chart-list">{items.map((x,i)=><div key={i}><div className="eq-chart-row"><span>{x.title}</span><strong>{x.detail}</strong></div><div className="eq-chart-track"><div className="eq-chart-fill" style={{width:`${Math.min(100,Math.max(0,x.value))}%`}}/></div></div>)}</div>}
function ChapterBars({chapters}:{chapters:Chapter[]}){
 const {locale}=useLanguage(),w=chartCopy[locale];return <div className="eq-chart-list"><div className="eq-chart-legend"><span><i className="eq-chart-swatch eq-chart-good"/>{w.correct}</span><span><i className="eq-chart-swatch eq-chart-bad"/>{w.incorrect}</span></div>{chapters.map(c=><div key={c.id}><div className="eq-chart-row"><span>{c.title}</span><strong>{number(c.rate)} %</strong></div><div className="eq-chart-track eq-chart-stacked" role="img" aria-label={`${c.title}: ${c.correct}/${c.total}`}><span className="eq-chart-good" style={{width:`${c.total?100*c.correct/c.total:0}%`}}/><span className="eq-chart-bad" style={{width:`${c.total?100*(c.total-c.correct)/c.total:0}%`}}/></div><p className="eq-chart-caption">{w.correct}: {c.correct} · {w.incorrect}: {c.total-c.correct} · {w.sample}: {c.total}</p></div>)}</div>
}
function ScoreChart({history}:{history:Point[]}){
 const {locale}=useLanguage(),w=chartCopy[locale];const pts=history.slice(-30),mean=pts.reduce((sum,p)=>sum+p.score,0)/Math.max(1,pts.length);const x=(i:number)=>pts.length===1?191:44+i*294/Math.max(1,pts.length-1);const y=(v:number)=>144-v*6;const date=(d:string)=>new Date(d).toLocaleDateString(locale,{day:"numeric",month:"short"});const ticks=Array.from(new Set([0,Math.floor((pts.length-1)/2),pts.length-1])).filter(i=>i>=0&&i<pts.length);
 return <div className="eq-chart-frame"><div className="eq-chart-legend"><span><i className="eq-chart-swatch eq-chart-fill"/>{labels[locale].average.split(" /")[0]}: {number(mean)}/20</span><span>{w.attempts} · {pts.length}</span></div><svg role="img" aria-label={labels[locale].activity+" (0–20)"} viewBox="0 0 368 180" className="eq-chart-svg" preserveAspectRatio="xMidYMid meet">{[0,5,10,15,20].map(v=><g key={v}><text x="34" y={y(v)+3} textAnchor="end" className="eq-chart-axis">{v}</text><line x1="44" x2="338" y1={y(v)} y2={y(v)} className="eq-chart-grid"/></g>)}<line x1="44" x2="338" y1={y(mean)} y2={y(mean)} className="eq-chart-mean"/><polyline fill="none" className="eq-chart-line" points={pts.map((p,i)=>`${x(i)},${y(p.score)}`).join(" ")}/>{pts.map((p,i)=><circle key={p.id} cx={x(i)} cy={y(p.score)} r="3.5" className="eq-chart-point"><title>{p.score}/20 · {new Date(p.date).toLocaleString(locale)}</title></circle>)}{ticks.map(i=><text key={i} x={x(i)} y="165" textAnchor={i===0&&pts.length>1?"start":i===pts.length-1&&pts.length>1?"end":"middle"} className="eq-chart-axis">{date(pts[i].date)}</text>)}</svg><p className="eq-chart-caption">{w.mean}: {number(mean)}/20 · {w.attempts}</p></div>
}
function CountChart({items,activity=false}:{items:{label:string;count:number}[];activity?:boolean}){
 const {locale}=useLanguage(),w=chartCopy[locale];if(!items.length||!items.some(i=>i.count>0))return <p className="eq-muted">{w.noData}</p>;const max=Math.max(1,...items.map(i=>i.count)),step=Math.max(1,Math.ceil(max/4)),top=step*Math.ceil(max/step),width=Math.max(340,items.length*38+50),area=width-52,slot=area/items.length,baseline=140;const y=(n:number)=>baseline-116*n/top;
 return <div className="eq-chart-frame"><p className="eq-chart-caption">{activity?w.day:w.count} · {items.reduce((sum,i)=>sum+i.count,0)} {activity?labels[locale].quizzes.toLowerCase():labels[locale].active.toLowerCase()}</p><div className="eq-chart-scroll"><svg role="img" aria-label={activity?labels[locale].volume:labels[locale].distribution} viewBox={`0 0 ${width} 178`} style={{minWidth:activity?Math.min(width,1000):undefined}} className="eq-chart-svg">{Array.from({length:top/step+1},(_,i)=>i*step).map(n=><g key={n}><text x="32" y={y(n)+3} textAnchor="end" className="eq-chart-axis">{n}</text><line x1="40" x2={width-12} y1={y(n)} y2={y(n)} className="eq-chart-grid"/></g>)}{items.map((item,i)=>{const cx=40+slot*(i+.5),bw=Math.min(42,slot*.66);return <g key={item.label}><rect x={cx-bw/2} y={y(item.count)} width={bw} height={baseline-y(item.count)} rx="2" className="eq-chart-column"><title>{item.label}: {item.count}</title></rect><text x={cx} y={Math.max(13,y(item.count)-5)} textAnchor="middle" className="eq-chart-axis">{item.count}</text><text x={cx} y="158" textAnchor="middle" className="eq-chart-axis">{activity?item.label.slice(5):item.label}</text></g>})}</svg></div></div>
}
const evaluationCopy = {
 fr: {
  copies: "Copies soumises", average: "Moyenne sur 20", hardest: "Questions les plus mal répondues",
  attempts: "réponses incorrectes", empty: "Aucune copie de devoir clôturé pour ces filtres.",
  noErrors: "Aucune réponse incorrecte pour ces filtres.", summary: "Synthèse IA",
  generate: "Générer la synthèse", generating: "Génération en cours…",
  unconfigured: "La synthèse IA est indisponible : le modèle local (Ollama) ne répond pas.",
  retry: "La synthèse IA est temporairement indisponible. Réessayez.",
  summaryHint: "Faites ressortir les notions à retravailler à partir des résultats de la classe.",
  byQuestion: "Résultats par question", studentCopies: "Copies des étudiants",
  question: "Question", chapter: "Chapitre", correct: "Bonnes réponses", rate: "Réussite",
  student: "Étudiant", assignment: "Devoir", submittedAt: "Remise", score: "Note",
  practice: "Entraînements et statistiques détaillées",
 },
 en: {
  copies: "Submitted assignments", average: "Average out of 20", hardest: "Most missed questions",
  attempts: "incorrect answers", empty: "No submissions from closed assignments match these filters.",
  noErrors: "No incorrect answers match these filters.", summary: "AI summary",
  generate: "Generate summary", generating: "Generating…",
  unconfigured: "The AI summary is unavailable: the local model (Ollama) is not responding.",
  retry: "The AI summary is temporarily unavailable. Try again.",
  summaryHint: "Identify concepts to revisit using the class results.",
  byQuestion: "Results by question", studentCopies: "Student submissions",
  question: "Question", chapter: "Chapter", correct: "Correct answers", rate: "Success rate",
  student: "Student", assignment: "Assignment", submittedAt: "Submitted", score: "Score",
  practice: "Practice and detailed statistics",
 },
 ar: {
  copies: "الإجابات المسلّمة", average: "المتوسط من 20", hardest: "الأسئلة الأكثر خطأً",
  attempts: "إجابات خاطئة", empty: "لا توجد إجابات لواجبات مغلقة ضمن هذه الفلاتر.",
  noErrors: "لا توجد إجابات خاطئة ضمن هذه الفلاتر.", summary: "ملخص الذكاء الاصطناعي",
  generate: "إنشاء الملخص", generating: "جارٍ الإنشاء…",
  unconfigured: "الملخص غير متاح: النموذج المحلي (Ollama) لا يستجيب.",
  retry: "الملخص غير متاح مؤقتًا. حاول مرة أخرى.",
  summaryHint: "حدّد المفاهيم التي تحتاج إلى مراجعة بناءً على نتائج الصف.",
  byQuestion: "النتائج حسب السؤال", studentCopies: "إجابات الطلاب",
  question: "السؤال", chapter: "الفصل", correct: "الإجابات الصحيحة", rate: "نسبة النجاح",
  student: "الطالب", assignment: "الواجب", submittedAt: "التسليم", score: "الدرجة",
  practice: "التدريبات والإحصاءات التفصيلية",
 },
} as const

type SummaryResult = {status:"ready";text:string}|{status:"unconfigured"|"empty"|"retry"}

function TeacherEvaluation({evaluation, token, filters}:{
 evaluation:Evaluation; token:string; filters:Record<string,string>
}) {
 const {locale}=useLanguage()
 const w=evaluationCopy[locale]
 const [summary,setSummary]=useState<SummaryResult|null>(null)
 const [busy,setBusy]=useState(false)
 const display=new Intl.NumberFormat(locale,{maximumFractionDigits:2})
 const incorrect=evaluation.questions.filter(q=>q.correct<q.total).slice(0,4)
 async function generate() {
  if(busy) return
  setBusy(true)
  try {
   setSummary(await api<SummaryResult>(token,"teacher/statistics/summary/","POST",{...filters, language:locale}))
  } catch {
   setSummary({status:"retry"})
  } finally {
   setBusy(false)
  }
 }
 return <>
  <article className="eq-quiz-card space-y-3">
   <div className="flex flex-wrap items-center justify-between gap-3">
    <h3>{w.summary}</h3>
    <button type="button" className="eq-user-secondary" disabled={busy||!evaluation.submitted} onClick={()=>void generate()}>{busy?w.generating:w.generate}</button>
   </div>
   <div aria-live="polite">{summary?.status==="ready"?
    <p className="whitespace-pre-line">{summary.text}</p>:
    <p className="eq-muted">{summary?.status==="unconfigured"?w.unconfigured:summary?.status==="retry"?w.retry:summary?.status==="empty"?w.empty:w.summaryHint}</p>}</div>
  </article>
  <div className="grid grid-cols-2 gap-3">
   <article className="eq-quiz-card"><p className="eq-muted">{w.copies}</p><strong className="text-3xl">{evaluation.submitted}</strong></article>
   <article className="eq-quiz-card"><p className="eq-muted">{w.average}</p><strong className="text-3xl">{evaluation.average===null?"–":display.format(evaluation.average)}</strong></article>
  </div>
  <article className="eq-quiz-card space-y-3">
   <h3>{w.hardest}</h3>
   {incorrect.length>0 ? <Bars items={incorrect.map(q=>{
    const errors=q.total-q.correct
    const rate=100*errors/q.total
    return {title:q.stem,value:rate,detail:`${display.format(rate)} % · ${errors}/${q.total} ${w.attempts}`}
   })}/> : <div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{evaluation.submitted?w.noErrors:w.empty}</p></div>}
  </article>
  <details className="eq-quiz-card space-y-3">
   <summary className="cursor-pointer font-semibold">{w.byQuestion}</summary>
   {evaluation.questions.length ? <div className="overflow-x-auto"><table className="w-full text-sm">
    <thead><tr>{[w.question,w.chapter,w.correct,w.rate].map(label=><th key={label} scope="col" className="p-2 text-start">{label}</th>)}</tr></thead>
    <tbody>{evaluation.questions.map((q,i)=><tr key={i} className="border-t border-[var(--eq-border)]">
     <td className="p-2"><QuizMathText text={q.stem}/></td><td className="p-2">{q.chapter||"–"}</td>
     <td className="p-2 whitespace-nowrap">{q.correct}/{q.total}</td><td className="p-2 whitespace-nowrap">{display.format(100*q.correct/q.total)} %</td>
    </tr>)}</tbody>
   </table></div>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div>}
  </details>
  <details className="eq-quiz-card space-y-3">
   <summary className="cursor-pointer font-semibold">{w.studentCopies}</summary>
   {evaluation.copies.length ? <div className="overflow-x-auto"><table className="w-full text-sm">
    <thead><tr>{[w.student,w.assignment,w.submittedAt,w.correct,w.score].map(label=><th key={label} scope="col" className="p-2 text-start">{label}</th>)}</tr></thead>
    <tbody>{evaluation.copies.map(copy=><tr key={copy.id} className="border-t border-[var(--eq-border)]">
     <td className="p-2">{copy.student}</td><td className="p-2">{copy.assignment}</td>
     <td className="p-2">{new Date(copy.submitted_at).toLocaleDateString(locale)}</td>
     <td className="p-2 whitespace-nowrap">{copy.correct}/{copy.total}</td>
     <td className="p-2 whitespace-nowrap">{display.format(copy.score)}/20</td>
    </tr>)}</tbody>
   </table></div>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div>}
  </details>
 </>
}

export function AestheticSelect({value,options,placeholder,disabled=false,onChange}:{value:string;options:{id:string;title:string}[];placeholder:string;disabled?:boolean;onChange:(v:string)=>void}){
 const [open,setOpen]=useState(false)
 const selected=options.find(o=>o.id===value)
 return <div className={`eq-custom-select${disabled?" is-disabled":""}`} tabIndex={-1} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node))setOpen(false)}}>
  <button type="button" className="eq-custom-select-trigger" disabled={disabled} aria-expanded={open} onClick={()=>setOpen(v=>!v)}>
   <span className={selected?"":"eq-placeholder"}>{selected?selected.title:placeholder}</span>
   <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={open?"m18 15-6-6-6 6":"m6 9 6 6 6-6"}/></svg>
  </button>
  {open&&<ul className="eq-custom-select-menu" role="listbox">
   <li><button type="button" className={!value?"is-active":""} onClick={()=>{onChange("");setOpen(false)}}>{placeholder}</button></li>
   {options.map(o=><li key={o.id}><button type="button" className={value===o.id?"is-active":""} onClick={()=>{onChange(o.id);setOpen(false)}}>{o.title}</button></li>)}
  </ul>}
 </div>
}
export function AestheticDate({value,onChange,locale}:{value:string;onChange:(v:string)=>void;locale:string}){
 const [open,setOpen]=useState(false)
 const initial=value?new Date(value+"T00:00:00"):new Date()
 const [view,setView]=useState(()=>({y:initial.getFullYear(),m:initial.getMonth()}))
 const formatted=value?new Date(value+"T00:00:00").toLocaleDateString(locale,{day:"numeric",month:"short",year:"numeric"}):""
 const placeholder={fr:"Choisir une date",en:"Select a date",ar:"اختر تاريخًا"}[locale as "fr"|"en"|"ar"]??"Choisir une date"
 const todayStr=new Date().toISOString().slice(0,10)
 const monthLabel=new Date(view.y,view.m,1).toLocaleDateString(locale,{month:"long",year:"numeric"})
 const firstDay=(new Date(view.y,view.m,1).getDay()+6)%7
 const daysInMonth=new Date(view.y,view.m+1,0).getDate()
 const weekdays=locale==="en"?["Mo","Tu","We","Th","Fr","Sa","Su"]:["Lu","Ma","Me","Je","Ve","Sa","Di"]
 const cells:(number|null)[]=[...Array(firstDay).fill(null),...Array.from({length:daysInMonth},(_,i)=>i+1)]
 function pick(d:number){
  const iso=`${view.y}-${String(view.m+1).padStart(2,"0")}-${String(d).padStart(2,"0")}`
  onChange(iso);setOpen(false)
 }
 function shift(delta:number){
  const next=new Date(view.y,view.m+delta,1)
  setView({y:next.getFullYear(),m:next.getMonth()})
 }
 return <div className="eq-date-wrap" tabIndex={-1} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node))setOpen(false)}}>
  <button type="button" className="eq-date-field" aria-expanded={open} onClick={()=>{if(!open){const d=value?new Date(value+"T00:00:00"):new Date();setView({y:d.getFullYear(),m:d.getMonth()})}setOpen(v=>!v)}}>
   <span className={`eq-date-label${value?"":" eq-placeholder"}`}>{formatted||placeholder}</span>
   <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="3"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>
  </button>
  {open&&<div className="eq-cal-popover" role="dialog" aria-label={placeholder}>
   <div className="eq-cal-head">
    <button type="button" className="eq-cal-nav" onClick={()=>shift(-1)} aria-label="Mois précédent">‹</button>
    <span className="eq-cal-title">{monthLabel}</span>
    <button type="button" className="eq-cal-nav" onClick={()=>shift(1)} aria-label="Mois suivant">›</button>
   </div>
   <div className="eq-cal-weekdays">{weekdays.map(w=><span key={w}>{w}</span>)}</div>
   <div className="eq-cal-grid">{cells.map((d,i)=>{
    if(d===null)return <span key={`e-${i}`}/>
    const iso=`${view.y}-${String(view.m+1).padStart(2,"0")}-${String(d).padStart(2,"0")}`
    const cls=`eq-cal-day${iso===value?" is-selected":""}${iso===todayStr?" is-today":""}`
    return <button key={iso} type="button" className={cls} onClick={()=>pick(d)}>{d}</button>
   })}</div>
   <div className="eq-cal-foot">
    <button type="button" onClick={()=>{onChange("");setOpen(false)}}>{locale==="en"?"Clear":"Effacer"}</button>
    <button type="button" className="is-primary" onClick={()=>{onChange(todayStr);setOpen(false)}}>{locale==="en"?"Today":"Aujourd’hui"}</button>
   </div>
  </div>}
 </div>
}
export function StatisticsPanel({token,role}:{token:string;role:"STUDENT"|"TEACHER"}){
 const {locale}=useLanguage(),w=labels[locale];const teacher=role==="TEACHER";const [module,setModule]=useState(""),[chapter,setChapter]=useState(""),[start,setStart]=useState(""),[end,setEnd]=useState(""),[student,setStudent]=useState<Student|null>(null),[data,setData]=useState<Stats|null>(null),[options,setOptions]=useState<Opt[]>([]),[chapterOptions,setChapterOptions]=useState<Chapter[]>([]),[error,setError]=useState(false),[revision,setRevision]=useState(0),[query,setQuery]=useState("")
 useEffect(()=>{const c=new AbortController();const q=new URLSearchParams();if(module)q.set("module",module);if(chapter)q.set("chapter",chapter);if(start)q.set("start",start);if(end)q.set("end",end);const path=teacher?`teacher/statistics/${student?`students/${student.id}/`:""}`:"student/statistics/";api<Stats>(token,path+"?"+q,"GET",undefined,c.signal).then(v=>{if(c.signal.aborted)return;setData(v);if(v.available_modules)setOptions(v.available_modules);if(!chapter)setChapterOptions(v.chapter_options??v.chapters??[]);setError(false)}).catch(()=>{if(!c.signal.aborted)setError(true)});return()=>c.abort()},[token,teacher,module,chapter,start,end,student,revision])
 function reset(){setData(null);setError(false)}
 const metrics=data?.quizzes!==undefined
 const moduleSelected=Boolean(module)
 const meanLabel=chapter?w.chapterAverage:w.moduleAverage
 const evaluation=teacher&&!student?data?.evaluation:undefined
 const evaluationFilters={module,...(chapter?{chapter}:{}),...(start?{start}:{}),...(end?{end}:{})}
 const evaluationKey=JSON.stringify([evaluationFilters,revision,locale])
 return <section className="eq-quiz eq-statistics space-y-4"><header className="eq-section-heading">{student&&<button type="button" className="eqx-link eqx-back" onClick={()=>{reset();setStudent(null)}}><span aria-hidden="true">&larr; </span>{w.back}</button>}<h2 className="eq-page-title">{student?student.name:teacher?w.stats:w.progress}</h2>{student&&<p className="eq-muted">{w.stats}</p>}</header><div className="eq-quiz-card grid gap-3 sm:grid-cols-2"><label>{w.module}{student?<div className="eq-fixed-filter"><span>{options.find(m=>m.id===module)?.title??module}</span><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg></div>:<AestheticSelect value={module} options={options} placeholder={teacher?w.selectModule:w.allModules} onChange={v=>{reset();setStudent(null);setChapter("");setChapterOptions([]);setModule(v)}}/>}</label><label>{w.chapter}<AestheticSelect value={chapter} options={chapterOptions} placeholder={w.all} disabled={!moduleSelected} onChange={v=>{reset();setChapter(v)}}/></label><label>{w.from}<AestheticDate value={start} locale={locale} onChange={v=>{reset();setStart(v)}}/></label><label>{w.to}<AestheticDate value={end} locale={locale} onChange={v=>{reset();setEnd(v)}}/></label><p className="eq-muted text-xs">{moduleSelected?w.filterHint:w.moduleHint}</p><button className="eq-user-secondary" onClick={()=>{reset();setRevision(v=>v+1)}}>{w.refresh}</button></div>{error&&<p role="alert">{w.error}</p>}{!data&&!error&&<WorkspaceLoading label={w.loading} compact/>}{teacher&&!module&&<div className="eq-stats-empty"><span className="eq-stats-empty-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M3 3v18h18"/><path d="M7 16l4-5 4 2 5-8"/></svg></span><h3>{w.selectModule}</h3><p>{w.moduleHint}</p>{options.length>0&&<div className="eq-stats-quick-pick">{options.map(m=><button key={m.id} type="button" onClick={()=>{reset();setStudent(null);setChapter("");setChapterOptions([]);setModule(m.id)}}>{m.title}</button>)}</div>}</div>}{evaluation&&<TeacherEvaluation key={evaluationKey} evaluation={evaluation} token={token} filters={evaluationFilters}/>}
 {metrics&&data&&(evaluation?
  <details className="eq-quiz-card space-y-4"><summary className="cursor-pointer font-semibold">{evaluationCopy[locale].practice}</summary>{statisticsDetails()}</details>:statisticsDetails())}
 </section>
 function statisticsDetails(){if(!data)return null;return <><div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{[[w.quizzes,data.quizzes],[w.correct,data.correct],[w.total,data.total],...(moduleSelected?[[meanLabel,data.average==null?"—":`${number(data.average)}/20`],[w.rate,data.rate==null?"—":`${data.rate}%`],...(teacher&&!student?[[w.active,data.active_students],[w.roster,data.roster_count]]:[[w.best,data.best==null?"—":`${number(data.best)}/20`],[w.last,data.last==null?"—":`${number(data.last)}/20`]])]:[])].map(([label,v])=><div key={String(label)} className="eq-quiz-card"><p className="eq-muted text-sm">{label}</p><strong className="text-2xl">{typeof v==="number"?number(v):v??"—"}</strong></div>)}</div>{moduleSelected&&data.history&&<article className="eq-quiz-card"><h3>{w.activity}</h3>{data.history.length?<ScoreChart history={data.history}/>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div></div>}</article>}{moduleSelected&&data.chapters&&<article className="eq-quiz-card space-y-3"><h3>{w.chapters}</h3>{data.chapters.length?<ChapterBars chapters={data.chapters}/>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div></div>}</article>}{!moduleSelected&&!teacher&&data.modules&&<article className="eq-quiz-card space-y-3"><h3>{w.modules}</h3>{data.modules.length?<><Bars items={data.modules.map(m=>({title:m.title,value:m.average*5,detail:`${number(m.average)}/20 · ${m.quizzes} ${w.quizzes.toLocaleLowerCase(locale)}`}))}/><div className="flex flex-wrap gap-2">{data.modules.map(m=><button key={m.id} type="button" className="eq-user-secondary" onClick={()=>{reset();setChapter("");setChapterOptions([]);setModule(m.id)}}>{m.title}</button>)}</div></>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div></div>}</article>}{data.orientations&&<article className="eq-quiz-card space-y-3"><h3>Réussite par orientation — entraînements</h3><p className="eq-muted">Taux de bonnes réponses et volume évalué, pour les filtres sélectionnés. Une orientation non évaluée n’est pas notée zéro.</p>{data.orientations.length?<Bars items={[...data.orientations].sort((a,b)=>a.rate-b.rate).map(o=>({title:o.title,value:o.rate,detail:`${number(o.rate)} % · ${o.correct}/${o.total} réponses`}))}/>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div></div>}</article>}{data.assignment_orientations&&<article className="eq-quiz-card space-y-3"><h3>Réussite par orientation — devoirs clôturés</h3><p className="eq-muted">Les résultats des devoirs restent distincts des entraînements.</p>{data.assignment_orientations.length?<Bars items={[...data.assignment_orientations].sort((a,b)=>a.rate-b.rate).map(o=>({title:o.title,value:o.rate,detail:`${number(o.rate)} % · ${o.correct}/${o.total} réponses`}))}/>:<div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><p>{w.empty}</p></div></div>}</article>}{data.activity&&<article className="eq-quiz-card space-y-3"><h3>{w.volume}</h3><CountChart activity items={data.activity.slice(-30).map(a=>({label:a.date,count:a.count}))}/></article>}{data.distribution&&<article className="eq-quiz-card space-y-3"><h3>{w.distribution}</h3><CountChart items={data.distribution}/></article>}{data.students&&<article className="eq-quiz-card space-y-3"><h3>{w.students}</h3><p className="eq-muted">{w.privateHint}</p><input className="eq-user-secondary w-full" placeholder={w.search} value={query} onChange={e=>setQuery(e.target.value)}/><div className="overflow-x-auto"><table className="w-full text-sm eq-ranking-table"><thead><tr>{[w.rank,w.name,w.average,w.quizzes,w.last,""] .map((x,i)=><th key={i} className="p-2 text-start">{x}</th>)}</tr></thead><tbody>{data.students.filter(s=>s.name.toLowerCase().includes(query.toLowerCase())).map(s=><tr key={s.id} className="border-t border-[var(--eq-border)]"><td className="p-2">{s.rank??"—"}</td><td className="p-2">{s.name}</td><td className="p-2">{number(s.average)}</td><td className="p-2">{s.quizzes}</td><td className="p-2">{number(s.last)}</td><td><button type="button" className="eq-link-action" onClick={()=>{reset();setStudent(s)}}>{w.detail}</button></td></tr>)}</tbody></table></div></article>}{data.history&&<article className="eq-quiz-card space-y-2"><h3>{w.history}</h3><ul className="eqx-history">{[...data.history].reverse().map(p=><li key={p.id}><strong>{p.module}</strong><time>{new Date(p.date).toLocaleString(locale,{dateStyle:"medium",timeStyle:"short"})}</time><b data-low={p.score<10}>{p.score}/20</b></li>)}</ul></article>}</>}

}
function Review({r,token,onSaved}:{r:Report;token:string;onSaved:()=>void}){const {locale}=useLanguage(),w=labels[locale],l=langIndex[locale];const [status,setStatus]=useState(r.status),[comment,setComment]=useState(r.admin_comment),[busy,setBusy]=useState(false),[error,setError]=useState(false);async function save(e:FormEvent){e.preventDefault();if((status==="RESOLVED"||status==="DISMISSED")&&!window.confirm({fr:"Clôturer définitivement ce signalement ? Il sera conservé dans l’historique, sans modification possible.",en:"Permanently close this report? It will remain read-only in history.",ar:"هل تريد إغلاق البلاغ نهائياً؟ سيبقى في السجل للقراءة فقط."}[locale]))return;setBusy(true);setError(false);try{await api(token,`admin/reports/${r.id}/`,"PATCH",{status,admin_comment:comment});onSaved()}catch{setError(true)}finally{setBusy(false)}}return <form className="space-y-2" onSubmit={save}><EqSelect className="eq-user-secondary w-full" aria-label={w.status} value={status} onChange={e=>setStatus(e.target.value as Report["status"])}>{Object.entries(statuses).map(([k,v])=><option key={k} value={k}>{v[l]}</option>)}</EqSelect><textarea className="w-full rounded-lg border border-[var(--eq-border)] bg-transparent p-2" aria-label={w.adminComment} placeholder={w.adminComment} value={comment} maxLength={2000} onChange={e=>setComment(e.target.value)}/><button type="submit" className="eq-user-primary" disabled={busy}>{w.save}</button>{error&&<p role="alert">{w.error}</p>}</form>}
const reportTabs = {
  fr:{active:"À traiter",history:"Historique",closed:"Clôturé le",readonly:"Signalement clôturé — lecture seule",emptyActive:"Aucun signalement à traiter.",emptyHistory:"Aucun signalement clôturé."},
  en:{active:"To review",history:"History",closed:"Closed on",readonly:"Closed report — read only",emptyActive:"No reports to review.",emptyHistory:"No closed reports."},
  ar:{active:"قيد المعالجة",history:"السجل",closed:"أغلق في",readonly:"بلاغ مغلق — للقراءة فقط",emptyActive:"لا توجد بلاغات للمعالجة.",emptyHistory:"لا توجد بلاغات مغلقة."},
} as const
export function ReportsPanel({token,role,initialReceived=false}:{token:string;role:"ADMIN"|"TEACHER"|"STUDENT";initialReceived?:boolean}) {
  const {locale}=useLanguage(),w=labels[locale],l=langIndex[locale],admin=role==="ADMIN",tabs=reportTabs[locale];
  const [data,setData]=useState<ReportList|null>(null),[error,setError]=useState(false),[page,setPage]=useState(1),[filter,setFilter]=useState<"ACTIVE"|"HISTORY">("ACTIVE"),[revision,setRevision]=useState(0),[received,setReceived]=useState(role==="TEACHER"&&initialReceived);
  useEffect(()=>{if(role==="TEACHER"&&initialReceived){setReceived(true);setPage(1);setData(null)}},[role,initialReceived]);
  function reload(){setData(null);setError(false);setRevision(x=>x+1)}
  function switchTab(next:"ACTIVE"|"HISTORY"){if(next===filter)return;setFilter(next);setPage(1);setError(false);setData(null)}
  useEffect(()=>{const c=new AbortController();api<ReportList>(token,`${admin?"admin/":role==="TEACHER"&&received?"teacher/":""}reports/?page=${page}${admin?`&status=${filter}`:""}`,"GET",undefined,c.signal).then(v=>{if(!c.signal.aborted){setData(v);setError(false)}}).catch(()=>{if(!c.signal.aborted)setError(true)});return()=>c.abort()},[token,admin,page,filter,revision,role,received]);
  return <section className="eq-quiz eq-reports-page space-y-4">
    <header className="eq-section-heading"><h2 className="eq-page-title">{w.reports}</h2></header>
    {role==="TEACHER"&&<div className="flex flex-wrap gap-2"><button type="button" className={!received?"eq-user-primary":"eq-user-secondary"} aria-pressed={!received} onClick={()=>{setReceived(false);setPage(1);reload()}}>Mes signalements</button><button type="button" className={received?"eq-user-primary":"eq-user-secondary"} aria-pressed={received} onClick={()=>{setReceived(true);setPage(1);reload()}}>Signalements des étudiants</button></div>}
    {!admin&&!received&&<article className="eq-quiz-card space-y-3"><h3>{role==="STUDENT"?reportCopy[locale].title:w.technical}</h3>{role==="STUDENT"?<StudentReportForm token={token} onSaved={()=>{setPage(1);reload()}}/>:<ReportForm token={token} onSaved={()=>{setPage(1);reload()}}/>}</article>}
    {admin&&<><div className="grid grid-cols-2 gap-2 sm:grid-cols-4">{Object.entries(statuses).map(([k,v])=><div key={k} className="eq-quiz-card"><p>{v[l]}</p><strong className="text-xl">{data?.counts?.[k as Report["status"]]??"—"}</strong></div>)}</div>
      <div className="flex flex-wrap gap-2" aria-label={w.reports}><button type="button" className={filter==="ACTIVE"?"eq-user-primary":"eq-user-secondary"} aria-pressed={filter==="ACTIVE"} onClick={()=>switchTab("ACTIVE")}>{tabs.active}</button><button type="button" className={filter==="HISTORY"?"eq-user-primary":"eq-user-secondary"} aria-pressed={filter==="HISTORY"} onClick={()=>switchTab("HISTORY")}>{tabs.history}</button></div></>}
    <section className="eq-reports-list"><div className="eq-attempt-head"><h3>{admin?(filter==="ACTIVE"?tabs.active:tabs.history):received?"Signalements pédagogiques reçus":w.mine}</h3><button className="eq-user-secondary" onClick={reload}>{w.refresh}</button></div>
    {error?<p role="alert">{w.error}</p>:!data?<WorkspaceLoading label={w.loading} compact/>:data.results.length===0?<div className="eq-empty-state eq-report-empty"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><h3>{admin?(filter==="ACTIVE"?tabs.emptyActive:tabs.emptyHistory):received?"Aucun signalement pédagogique reçu.":"Aucun signalement envoyé."}</h3><p>{received?"Les signalements concernant vos cours apparaîtront ici.":admin?"Les signalements seront disponibles dans cette section.":"Vous retrouverez ici l’historique et le suivi de vos signalements."}</p></div>:data.results.map(r=>{
      const closed=r.status==="RESOLVED"||r.status==="DISMISSED";
      return <article key={r.id} className="eq-quiz-card space-y-3"><div className="eq-attempt-head"><strong>{reasons[r.reason==="OTHER"&&r.comment.startsWith("Questions répétitives : ")?"REPETITION":r.reason][l]} {r.module?`· ${r.module}`:""}</strong><span>{statuses[r.status][l]}</span></div><p className="eq-muted">{new Date(r.created_at).toLocaleString(locale)}{r.question_index!==null?` · ${w.question} ${r.question_index+1}`:""}</p>{r.reporter&&<p>{w.reporter}: {r.reporter.name} ({r.reporter.role})</p>}<p className="whitespace-pre-wrap break-words">{r.comment}</p>{r.question&&<details><summary>{w.question}</summary><QuestionDetails q={r.question}/></details>}
        {admin&&!closed&&filter==="ACTIVE"?<Review r={r} token={token} onSaved={()=>{setPage(1);reload()}}/>:<>{r.admin_comment&&<p className="whitespace-pre-wrap break-words">{w.adminComment}: {r.admin_comment}</p>}{closed&&r.resolved_at&&<p className="eq-muted">{tabs.closed} {new Date(r.resolved_at).toLocaleString(locale)}</p>}{admin&&closed&&<p className="eq-muted">{tabs.readonly}</p>}</>}
      </article>
    })}
    {(page>1||data?.has_next)&&<div className="eq-attempt-head"><button className="eq-user-secondary" disabled={page===1} onClick={()=>{setData(null);setError(false);setPage(v=>v-1)}}>{w.previous}</button><span>{page}</span><button className="eq-user-secondary" disabled={!data?.has_next} onClick={()=>{setData(null);setError(false);setPage(v=>v+1)}}>{w.next}</button></div>}</section>
  </section>
}
