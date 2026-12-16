"use client"
import {useEffect,useState} from "react"
import {ChoiceIcon} from "./QuizChoice"
type Result={module:string;date:string;score:number;correct:number;total:number}
const base=(process.env.NEXT_PUBLIC_API_URL||"http://127.0.0.1:8000").replace(/\/+$/, "")+"/api/student/statistics/"
export function StudentTrainingShortcut({token,onStart,onHistory}:{token?:string;onStart:()=>void;onHistory:()=>void}){
 const [last,setLast]=useState<Result|null>(null),[state,setState]=useState<"loading"|"ready"|"error">("loading")
 useEffect(()=>{
  setLast(null);setState("loading")
  if(!token){setState("error");return}
  const controller=new AbortController()
  fetch(base,{headers:{Authorization:`Bearer ${token}`},signal:controller.signal,cache:"no-store",redirect:"error"}).then(async response=>{
   if(!response.ok)throw Error("statistics")
   const data=await response.json()
   if(!Array.isArray(data.history))throw Error("history")
   const rows:Result[]=data.history.filter((r:Result)=>r&&typeof r.module==="string"&&typeof r.date==="string"&&Number.isFinite(Date.parse(r.date))&&typeof r.score==="number"&&Number.isFinite(r.score)&&r.score>=0&&r.score<=20&&Number.isInteger(r.total)&&r.total>0&&Number.isInteger(r.correct)&&r.correct>=0&&r.correct<=r.total)
   rows.sort((a,b)=>Date.parse(b.date)-Date.parse(a.date))
   if(!controller.signal.aborted){setLast(rows[0]??null);setState("ready")}
  }).catch(()=>{if(!controller.signal.aborted)setState("error")})
  return()=>controller.abort()
 },[token])
 return <section className="eq-training-banner" aria-label="Entraînement rapide"><div className="eq-training-intro"><span className="eq-training-icon"><ChoiceIcon name="training"/></span><div><span className="eq-training-kicker">ESPACE RÉVISION</span><h2>Entraînez-vous maintenant</h2><p>Un nouveau quiz pour consolider vos connaissances, à votre rythme.</p><button type="button" className="eq-training-cta" onClick={onStart}>Commencer un entraînement <ChoiceIcon name="arrow"/></button></div></div><div className="eq-training-result"><span>Dernier entraînement</span>{state==="loading"?<p role="status">Chargement du résultat…</p>:state==="error"?<p>Résultat indisponible pour le moment.</p>:last?<><strong>{last.score.toLocaleString("fr-FR",{maximumFractionDigits:2})}<small>/20</small></strong><p>{last.module} · {last.correct}/{last.total} bonnes réponses</p><button type="button" onClick={onHistory}>Voir les résultats <ChoiceIcon name="arrow"/></button></>:<p>Votre premier résultat apparaîtra ici après un entraînement terminé.</p>}</div></section>
}
