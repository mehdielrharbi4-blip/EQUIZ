"use client"

import { useEffect, useRef, useState } from "react"
import type { UserMeResponse } from "@/lib/api/auth-contract"
import { useLanguage } from "./LanguageProvider"

const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const labels = {
  fr: {profile:"Mon profil", active:"Actif", role:"Rôle", status:"Statut", email:"Identifiant de connexion", id:"Identifiant E-QUIZ", promotions:"Promotion(s)", none:"Aucune promotion attribuée", loading:"Chargement des promotions…", unavailable:"Promotions indisponibles", retry:"Réessayer"},
  en: {profile:"My profile", active:"Active", role:"Role", status:"Status", email:"Sign-in ID", id:"E-QUIZ ID", promotions:"Cohort(s)", none:"No assigned cohort", loading:"Loading cohorts…", unavailable:"Cohorts unavailable", retry:"Retry"},
  ar: {profile:"ملفي الشخصي", active:"نشط", role:"الدور", status:"الحالة", email:"معرّف تسجيل الدخول", id:"معرّف E-QUIZ", promotions:"الأفواج", none:"لا يوجد فوج معيّن", loading:"جار تحميل الأفواج…", unavailable:"الأفواج غير متاحة", retry:"إعادة المحاولة"},
} as const
const roles = {ADMIN:"role.admin",TEACHER:"role.teacher",STUDENT:"role.student"} as const

type Promotion = {id:string; cursus:string; niveau:string; annee:number; annee_diplomation:number}
function record(v:unknown):v is Record<string,unknown>{return typeof v==="object"&&v!==null&&!Array.isArray(v)}
function promotion(v:unknown):v is Promotion {
  return record(v)&&typeof v.id==="string"&&typeof v.cursus==="string"&&typeof v.niveau==="string"&&typeof v.annee==="number"&&typeof v.annee_diplomation==="number"&&v.archivee===false
}

export function ProfileBar({user,token}:{user:UserMeResponse;token?:string}) {
  const {locale,t}=useLanguage(), w=labels[locale]
  const profileRef=useRef<HTMLDetailsElement>(null)
  useEffect(()=>{
    const close=(event:Event)=>{const el=profileRef.current;if(el?.open&&event.target instanceof Node&&!el.contains(event.target))el.open=false}
    const onKey=(event:KeyboardEvent)=>{if(event.key==="Escape"&&profileRef.current)profileRef.current.open=false}
    document.addEventListener("pointerdown",close);document.addEventListener("scroll",close,true);document.addEventListener("keydown",onKey)
    return()=>{document.removeEventListener("pointerdown",close);document.removeEventListener("scroll",close,true);document.removeEventListener("keydown",onKey)}
  },[])
  const [rows,setRows]=useState<Promotion[]|null>(null)
  const [failed,setFailed]=useState(false)
  const [revision,setRevision]=useState(0)
  useEffect(()=>{
    if(user.role==="ADMIN"||!token)return
    const controller=new AbortController()
    async function load(){
      const res=await fetch(base+"academics/me/promotions/",{headers:{Authorization:`Bearer ${token}`},signal:controller.signal,cache:"no-store"})
      if(!res.ok)throw Error("profile promotions")
      const data:unknown=await res.json()
      if(!record(data)||!Array.isArray(data.promotions)||!data.promotions.every(promotion))throw Error("profile response")
      if(!controller.signal.aborted){setRows(data.promotions);setFailed(false)}
    }
    load().catch(()=>{if(!controller.signal.aborted)setFailed(true)})
    return ()=>controller.abort()
  },[token,user.role,revision])
  const initials=[user.prenom,user.nom].map(x=>Array.from(x.trim())[0]??"").join("").toUpperCase()||"?"
  const role=t(roles[user.role])
  return <details ref={profileRef} className="eq-profile" aria-label={w.profile}>
    <summary className="eq-profile-trigger">
      <span className="eq-profile-avatar" aria-hidden="true">{initials}</span>
      <span className="eq-profile-name"><strong>{user.prenom} {user.nom}</strong><small>{role} <span aria-hidden="true">·</span> {w.active}</small></span>
      <span className="eq-profile-chevron" aria-hidden="true">⌄</span>
    </summary>
    <div className="eq-profile-panel">
      <h2>{w.profile}</h2>
      <dl>
        <dt>{w.role}</dt><dd>{role}</dd>
        <dt>{w.status}</dt><dd>{w.active}</dd>
        <dt>{w.email}</dt><dd dir="ltr">{user.email}</dd>
        <dt>{w.id}</dt><dd dir="ltr" className="eq-profile-id">{user.id}</dd>
        {user.role!=="ADMIN"&&<><dt>{w.promotions}</dt><dd>
          {failed||!token?<>{w.unavailable}{token&&<button type="button" className="eq-user-secondary eq-profile-retry" onClick={()=>{setFailed(false);setRows(null);setRevision(n=>n+1)}}>{w.retry}</button>}</>:rows===null?w.loading:rows.length===0?w.none:<ul>{rows.map(p=><li key={p.id}>{p.cursus} · {p.niveau} · {p.annee}/{p.annee+1}</li>)}</ul>}
        </dd></>}
      </dl>
    </div>
  </details>
}
