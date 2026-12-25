"use client"

import { useEffect, useRef, useState } from "react"
import { useLanguage } from "./LanguageProvider"
import { ReportForm } from "./StatisticsReports"
import { WorkspaceLoading } from "./WorkspaceLoading"
import { QuizMathText as ScientificText } from "./QuizMathText"

const base=(process.env.NEXT_PUBLIC_API_URL||"http://127.0.0.1:8000").replace(/\/+$/,"")+"/api/student/quiz/"
const letters=["A","B","C","D"] as const
type Letter=typeof letters[number]
import { displayChoices } from "./choice-display"
export { displayChoices } from "./choice-display"
export type PublicQuestion={stem:string;choices:string[];difficulty:string;orientation?:string}
// The trusted E generator will return this ticket once; never store the lease in browser storage.
export type AttemptTicket={id:string;lease:string;heartbeat_seconds:number;response_format:"single"|"multiple";questions:PublicQuestion[]}
type Summary={id:string;module:string;icon:string;state:"SUBMITTED"|"CANCELLED";count:number;correct_count:number|null;created_at:string;ended_at:string|null}
type CorrectedQuestion=PublicQuestion&{orientation_labels?:Record<string,string>;correct:Letter[];submitted:Letter[];success:boolean;explanations:string[];source:{name?:string;page?:number;chapter_title:string;excerpt?:string}}
type Correction=Summary&{score:number;questions:CorrectedQuestion[]}
const correctionLabels={
 fr:{rate:"Taux de réussite",proof:"Extrait original du PDF",proofHint:"Texte extrait automatiquement : les formules peuvent avoir perdu leur mise en page. Consultez la page du PDF pour la notation originale.",newQuiz:"Nouveau quiz",questions:"questions",justification:"Justification",selected:"Votre choix"},
 en:{rate:"Success rate",proof:"Original PDF excerpt",proofHint:"Automatically extracted text: formulas may have lost their layout. Consult the PDF page for the original notation.",newQuiz:"New quiz",questions:"questions",justification:"Explanation",selected:"Your choice"},
 ar:{rate:"نسبة النجاح",proof:"مقتطف PDF الأصلي",proofHint:"قد يفقد النص المستخرج تنسيق المعادلات. راجع صفحة الملف الأصلية.",newQuiz:"اختبار جديد",questions:"أسئلة",justification:"التعليل",selected:"اختيارك"},
} as const
const words={
 fr:{history:"Historique des quiz",empty:"Aucun quiz terminé ou annulé pour le moment.",historyHint:"Retrouvez les résultats de vos tentatives et leurs corrections.",submitted:"Terminé",cancelled:"Annulé",correction:"Voir la correction",back:"Retour à l’historique",loading:"Chargement…",error:"Le service est temporairement indisponible.",retry:"Réessayer",previous:"Précédent",next:"Suivant",question:"Question",answered:"Réponses renseignées",submit:"Terminer le quiz",cancel:"Abandonner",confirm:"La tentative sera définitivement annulée. Continuer ?",confirmSubmit:"Soumettre définitivement vos réponses ?",expired:"Tentative interrompue. Elle ne peut pas être reprise.",uncertain:"Soumission non confirmée. Consultez votre historique avant de générer un autre quiz.",correct:"Correct",incorrect:"Incorrect",your:"Votre réponse",expected:"Bonne réponse",source:"Source",page:"p.",unanswered:"Sans réponse",score:"Note",single:"Choisissez une réponse.",multiple:"Choisissez les réponses exactes.",leave:"Retour",result:"Correction détaillée"},
 en:{history:"Quiz history",empty:"No completed or cancelled quizzes yet.",historyHint:"Review your attempts and their corrections.",submitted:"Completed",cancelled:"Cancelled",correction:"View correction",back:"Back to history",loading:"Loading…",error:"Service temporarily unavailable.",retry:"Try again",previous:"Previous",next:"Next",question:"Question",answered:"Answered questions",submit:"Finish quiz",cancel:"Abandon",confirm:"This attempt will be permanently cancelled. Continue?",confirmSubmit:"Submit your final answers?",expired:"Attempt interrupted. It cannot be resumed.",uncertain:"Submission not confirmed. Check your history before generating another quiz.",correct:"Correct",incorrect:"Incorrect",your:"Your answer",expected:"Correct answer",source:"Source",page:"p.",unanswered:"Unanswered",score:"Score",single:"Choose one answer.",multiple:"Choose all correct answers.",leave:"Back",result:"Detailed correction"},
 ar:{history:"سجل الاختبارات",empty:"لا توجد اختبارات مكتملة أو ملغاة بعد.",historyHint:"راجع نتائج محاولاتك وتصحيحاتها.",submitted:"مكتمل",cancelled:"ملغى",correction:"عرض التصحيح",back:"العودة إلى السجل",loading:"جار التحميل…",error:"الخدمة غير متاحة مؤقتاً.",retry:"إعادة المحاولة",previous:"السابق",next:"التالي",question:"السؤال",answered:"الأسئلة المجاب عنها",submit:"إنهاء الاختبار",cancel:"إلغاء المحاولة",confirm:"ستلغى المحاولة نهائياً. هل تريد المتابعة؟",confirmSubmit:"هل تريد إرسال إجاباتك نهائياً؟",expired:"انقطعت المحاولة ولا يمكن استئنافها.",uncertain:"لم يتم تأكيد الإرسال. راجع السجل قبل إنشاء اختبار آخر.",correct:"صحيح",incorrect:"غير صحيح",your:"إجابتك",expected:"الإجابة الصحيحة",source:"المصدر",page:"ص.",unanswered:"دون إجابة",score:"الدرجة",single:"اختر إجابة واحدة.",multiple:"اختر كل الإجابات الصحيحة.",leave:"رجوع",result:"التصحيح المفصل"},
} as const

async function request(token:string,path:string,body?:object,signal?:AbortSignal,keepalive=false):Promise<unknown>{
 // AbortSignal.timeout is not available in every browser/test DOM. Keep the same
 // 15-second deadline for requests without a caller-owned cancellation signal.
 const controller=signal?null:new AbortController()
 const timer=controller?setTimeout(()=>controller.abort(),15000):undefined
 try{
  const response=await fetch(base+path,{method:body===undefined?"GET":"POST",headers:{Authorization:`Bearer ${token}`,Accept:"application/json",...(body===undefined?{}:{"Content-Type":"application/json"})},...(body===undefined?{}:{body:JSON.stringify(body)}),cache:"no-store",redirect:"error",signal:signal??controller?.signal,keepalive})
  if(!response.ok)throw Error(`HTTP ${response.status}`)
  return await response.json()
 }finally{if(timer!==undefined)clearTimeout(timer)}
}
function object(v:unknown):v is Record<string,unknown>{return typeof v==="object"&&v!==null&&!Array.isArray(v)}
function isSummary(v:unknown):v is Summary{return object(v)&&typeof v.id==="string"&&typeof v.module==="string"&&typeof v.icon==="string"&&(v.state==="SUBMITTED"||v.state==="CANCELLED")&&typeof v.count==="number"&&v.count>0&&(v.correct_count===null||typeof v.correct_count==="number")&&typeof v.created_at==="string"&&(v.ended_at===null||typeof v.ended_at==="string")}
function answer(v:unknown,n:number):v is Letter[]{return Array.isArray(v)&&v.every(l=>letters.slice(0,n).includes(l as Letter))&&new Set(v).size===v.length}
function strings(v:unknown,n:number):v is string[]{return Array.isArray(v)&&v.length===n&&v.every(s=>typeof s==="string")}
function isCorrection(v:unknown):v is Correction{
 if(!object(v))return false
 const {score,questions}=v
 if(!isSummary(v)||v.state!=="SUBMITTED"||typeof score!=="number"||!Number.isFinite(score)||!Array.isArray(questions))return false
 return questions.length===v.count&&questions.every((q:unknown)=>object(q)&&typeof q.stem==="string"&&typeof q.difficulty==="string"&&Array.isArray(q.choices)&&(q.choices.length===3||q.choices.length===4)&&strings(q.choices,q.choices.length)&&strings(q.explanations,q.choices.length)&&answer(q.correct,q.choices.length)&&answer(q.submitted,q.choices.length)&&(q.choices.length===4||q.correct.length===1&&q.submitted.length<=1)&&typeof q.success==="boolean"&&(q.orientation_labels===undefined||(object(q.orientation_labels)&&Object.values(q.orientation_labels).every(v=>typeof v==="string")))&&object(q.source)&&(q.source.name===undefined||typeof q.source.name==="string")&&(q.source.page===undefined||typeof q.source.page==="number")&&typeof q.source.chapter_title==="string"&&(q.source.excerpt===undefined||typeof q.source.excerpt==="string"))
}

export function QuizCorrection({result,onBack,token}:{result:Correction;onBack:()=>void;token?:string}){
 const {locale}=useLanguage(),w=words[locale],l=correctionLabels[locale]
 return <section className="eq-quiz eq-attempt min-w-0 space-y-5">
  <header className="eq-quiz-heading"><h2>{w.result}</h2><p>{result.icon} {result.module}</p></header>
  <section className="eq-quiz-card"><div className="eq-quiz-metrics"><div><strong>{result.score.toFixed(2)}/20</strong><span>{w.score}</span></div><div><strong>{result.correct_count}/{result.count}</strong><span>{w.correct}</span></div><div><strong>{Math.round(100*(result.correct_count??0)/result.count)}%</strong><span>{l.rate}</span></div></div></section>
  {result.questions.map((q,i)=><article className="eq-quiz-card space-y-4 min-w-0" key={i}>
   <div className="eq-attempt-head"><strong className="text-sm">{w.question} {i+1}</strong><span className="eq-attempt-status" data-success={q.success}>{q.success?w.correct:w.incorrect}</span></div>
   <h3 className="eq-attempt-stem text-lg font-semibold leading-relaxed"><ScientificText text={q.stem}/></h3>
   <div className="grid gap-2 sm:grid-cols-2 text-sm"><div className="rounded-lg border border-[var(--eq-border)] p-3"><span className="eq-muted block">{w.your}</span><strong>{q.submitted.length ? q.submitted.map(l=><span key={l} className="block"><ScientificText text={displayChoices(q.choices)[letters.indexOf(l)]}/></span>) : w.unanswered}</strong></div><div className="rounded-lg border border-[var(--eq-border)] p-3"><span className="eq-muted block">{w.expected}</span><strong>{q.correct.map(l=><span key={l} className="block"><ScientificText text={displayChoices(q.choices)[letters.indexOf(l)]}/></span>)}</strong></div></div>
   <div className="grid gap-3">{displayChoices(q.choices).map((c,j)=><div key={j} className="eq-correction-choice space-y-2" data-correct={q.correct.includes(letters[j])}>
    <div className="flex flex-wrap items-start gap-2"><div className="min-w-0 flex-1 font-medium text-base leading-relaxed"><ScientificText text={c}/></div><span className="eq-attempt-status" data-success={q.correct.includes(letters[j])}>{q.correct.includes(letters[j])?w.correct:w.incorrect}</span></div>
    {q.submitted.includes(letters[j])&&<p className="eq-muted text-xs">{l.selected}</p>}
    {q.correct.includes(letters[j])&&<div className="space-y-1"><p className="eq-muted text-xs font-semibold">{l.justification}</p><div className="text-base leading-relaxed"><ScientificText text={q.explanations[j]}/></div></div>}
   </div>)}</div>
   <div className="rounded-lg border border-[var(--eq-border)] p-3 space-y-2"><p className="text-sm font-medium">{w.source}: {q.source.chapter_title}{q.source.name && <> · {q.source.name} · {w.page} {q.source.page}</>}</p>
   {q.source.excerpt && <details><summary className="cursor-pointer text-sm font-medium">{l.proof}</summary><p className="eq-muted text-xs leading-relaxed mt-2">{l.proofHint}</p><blockquote className="border-s-2 ps-3 whitespace-pre-wrap break-words text-sm leading-relaxed mt-3 max-h-80 overflow-y-auto">{q.source.excerpt}</blockquote></details>}</div>
   {token&&<ReportForm token={token} attemptId={result.id} index={i}/>}
  </article>)}
  <div className="eq-quiz-action"><button className="eq-user-primary" type="button" onClick={onBack}>{w.back}</button></div>
 </section>
}

export function QuizHistory({token,onNewQuiz}:{token:string;onNewQuiz?:()=>void}){
 const {locale}=useLanguage(),w=words[locale]
 const [page,setPage]=useState(1),[rows,setRows]=useState<Summary[]|null>(null),[next,setNext]=useState(false),[error,setError]=useState(false),[revision,setRevision]=useState(0),[selected,setSelected]=useState<string|null>(null),[result,setResult]=useState<Correction|null>(null)
 useEffect(()=>{
  const c=new AbortController()
  request(token,selected?`history/${selected}/`:`history/?page=${page}`,undefined,c.signal).then(v=>{
   if(c.signal.aborted)return
   if(selected){if(!isCorrection(v))throw Error("Correction");setResult(v)}
   else{if(!object(v)||!Array.isArray(v.results)||!v.results.every(isSummary)||typeof v.has_next!=="boolean")throw Error("History");setRows(v.results);setNext(v.has_next)}
  }).catch(()=>{if(!c.signal.aborted)setError(true)})
  return ()=>c.abort()
 },[token,page,revision,selected])
 function reset(){setError(false);setResult(null);setRows(null)}
 function change(p:number){reset();setPage(p)}
 function back(){reset();setSelected(null)}
 if(result&&selected)return <QuizCorrection result={result} onBack={back} token={token}/>
 return <section className="eq-quiz eq-attempt"><header className="eq-quiz-heading"><div className="eq-attempt-head"><h2>{w.history}</h2>{onNewQuiz&&<button type="button" className="eq-user-primary" onClick={onNewQuiz}>{correctionLabels[locale].newQuiz}</button>}</div><p>{w.historyHint}</p></header>
 {error?<div className="eq-quiz-card" role="alert">{w.error} <button className="eq-user-secondary" onClick={()=>{reset();setRevision(n=>n+1)}}>{w.retry}</button>{selected&&<button className="eq-user-secondary" onClick={back}>{w.back}</button>}</div>:selected||!rows?<WorkspaceLoading label={w.loading}/>:rows.length===0?<div className="eq-empty-state" role="status"><span className="eq-empty-icon" aria-hidden="true">✓</span><p>{w.empty}</p></div>:<>
 {rows.map(r=><article key={r.id} className="eq-quiz-card eqx-attempt">
  <div><strong>{r.icon} {r.module}</strong><p className="eq-muted">{new Date(r.created_at).toLocaleString(locale,{dateStyle:"medium",timeStyle:"short"})} · {r.count} {r.count===1&&locale!=="ar"?"question":correctionLabels[locale].questions}</p></div>
  <div className="eqx-grade">{r.state==="SUBMITTED"?<><strong>{(20*(r.correct_count??0)/r.count).toFixed(2)}<small>/20</small></strong><span>{w.score}</span></>:<strong className="eqx-none">&ndash;</strong>}</div>
  <div className="eqx-attempt-side"><span className="eqx-state" data-state={r.state}>{r.state==="SUBMITTED"?w.submitted:w.cancelled}</span>{r.state==="SUBMITTED"&&<button type="button" className="eqx-link" onClick={()=>{reset();setSelected(r.id)}}>{w.correction}</button>}</div>
 </article>)}
 <div className="eq-attempt-head"><button className="eq-user-secondary" disabled={page===1} onClick={()=>change(page-1)}>{w.previous}</button><span>{page}</span><button className="eq-user-secondary" disabled={!next} onClick={()=>change(page+1)}>{w.next}</button></div></>}
 </section>
}

/** E supplies a fresh server-issued ticket. No test questions or browser-issued attempts. */
export function QuizAttemptWorkspace({ticket,token,onExit}:{ticket:AttemptTicket;token:string;onExit:()=>void}){
 const {locale}=useLanguage(),w=words[locale]
 const [index,setIndex]=useState(0),[answers,setAnswers]=useState<Letter[][]>(()=>ticket.questions.map(()=>[])),[busy,setBusy]=useState(false),[failure,setFailure]=useState<"expired"|"uncertain"|null>(null),[result,setResult]=useState<Correction|null>(null)
 const done=useRef(false),pending=useRef(false),generation=useRef({run:0})
 const tokenRef=useRef(token)
 useEffect(()=>{tokenRef.current=token},[token])
 useEffect(()=>{
  const lifecycle=generation.current
  const run=++lifecycle.run
  const path=`attempts/${ticket.id}/`
  const abandon=()=>{if(done.current)return;done.current=true;void request(tokenRef.current,path+"cancel/",{lease:ticket.lease},undefined,true).catch(()=>{})}
  const heartbeat=window.setInterval(()=>{if(done.current||pending.current)return;void request(tokenRef.current,path+"heartbeat/",{lease:ticket.lease}).catch(()=>{if(done.current||pending.current)return;abandon();setFailure("expired")})},ticket.heartbeat_seconds*1000)
  window.addEventListener("pagehide",abandon)
  return ()=>{window.clearInterval(heartbeat);window.removeEventListener("pagehide",abandon);queueMicrotask(()=>{if(lifecycle.run===run)abandon()})}
 },[ticket.id,ticket.lease,ticket.heartbeat_seconds])
 function choose(l:Letter){if(done.current||pending.current)return;setAnswers(old=>old.map((a,i)=>i!==index?a:ticket.response_format==="single"?[l]:a.includes(l)?a.filter(x=>x!==l):[...a,l]))}
 async function submit(){
  if(done.current||pending.current||!window.confirm(w.confirmSubmit))return
  pending.current=true;setBusy(true)
  try{const v=await request(token,`attempts/${ticket.id}/submit/`,{lease:ticket.lease,answers});if(!isCorrection(v))throw Error("Result");done.current=true;setResult(v)}
  catch{done.current=true;void request(token,`attempts/${ticket.id}/cancel/`,{lease:ticket.lease},undefined,true).catch(()=>{});setFailure("uncertain")}
  finally{pending.current=false;setBusy(false)}
 }
 async function cancel(){if(done.current||pending.current||!window.confirm(w.confirm))return;done.current=true;setBusy(true);try{await request(token,`attempts/${ticket.id}/cancel/`,{lease:ticket.lease})}catch{/* lease expires even when offline */}finally{onExit()}}
 if(result)return <QuizCorrection result={result} onBack={onExit} token={token}/>
 if(failure)return <section className="eq-quiz-card" role="alert"><p>{w[failure]}</p><button className="eq-user-secondary" onClick={onExit}>{w.leave}</button></section>
 const q=ticket.questions[index],count=ticket.questions.length
 return <section className="eq-quiz eq-attempt"><header className="eq-quiz-heading"><span className="eq-session-eyebrow">E-QUIZ · Votre séance de révision</span><h2>{w.question} {index+1}<span className="eq-question-total"> / {count}</span></h2><p aria-live="polite">{w.answered}: {answers.filter(a=>a.length).length}/{count}</p><div className="eq-quiz-track" role="progressbar" aria-label="Progression du quiz" aria-valuemin={0} aria-valuemax={count} aria-valuenow={answers.filter(a=>a.length).length}><span style={{width:`${answers.filter(a=>a.length).length/count*100}%`}}/></div></header>
 <div className="eq-attempt-index" aria-label={w.question}>{answers.map((a,i)=><button type="button" key={i} disabled={busy} className="eq-user-secondary" data-answered={a.length>0} aria-current={i===index?"step":undefined} onClick={()=>setIndex(i)}>{i+1}</button>)}</div>
 <article key={index} className="eq-quiz-card motion-safe:animate-[eq-workspace-arrive_160ms_ease-out_both]"><h3 className="eq-attempt-stem text-lg font-semibold leading-relaxed"><ScientificText text={q.stem}/></h3><p className="eq-muted">{w[ticket.response_format]}</p><fieldset disabled={busy} className="eq-quiz-form">{displayChoices(q.choices).map((c,i)=><label key={i} className="eq-quiz-row" data-selected={answers[index].includes(letters[i])}><input type={ticket.response_format==="single"?"radio":"checkbox"} name={`attempt-${index}`} checked={answers[index].includes(letters[i])} onChange={()=>choose(letters[i])}/><span className="flex min-w-0 items-baseline gap-2 text-base font-medium leading-relaxed"><span className="min-w-0"><ScientificText text={c}/></span></span></label>)}</fieldset></article>
 <div className="eq-attempt-head"><button className="eq-user-secondary" disabled={busy||index===0} onClick={()=>setIndex(i=>i-1)}>{w.previous}</button><button className="eq-user-secondary" disabled={busy||index===count-1} onClick={()=>setIndex(i=>i+1)}>{w.next}</button></div>
 <div className="eq-quiz-action"><button className="eq-user-secondary" disabled={busy} onClick={()=>void cancel()}>{w.cancel}</button><button className="eq-user-primary" disabled={busy} onClick={()=>void submit()}>{w.submit}</button></div>
 </section>
}
