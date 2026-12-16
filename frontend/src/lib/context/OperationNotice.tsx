"use client"
import {useEffect,useRef} from "react"
import {useLanguage} from "./LanguageProvider"
import {ChoiceIcon} from "./QuizChoice"
export function OperationNotice({message,success,onClose}:{message:string;success:boolean;onClose:()=>void}){
 const ref=useRef<HTMLDialogElement>(null),{locale}=useLanguage()
 const words={fr:{success:"Opération réussie",error:"Opération impossible",ok:"D’accord"},en:{success:"Operation successful",error:"Operation failed",ok:"OK"},ar:{success:"تمت العملية",error:"تعذرت العملية",ok:"موافق"}}[locale]
 useEffect(()=>{const d=ref.current;if(!d)return;const previous=document.activeElement as HTMLElement|null;if(typeof d.showModal==="function"){if(!d.open)d.showModal()}else d.setAttribute("open", "");d.querySelector("button")?.focus();return()=>{if(d.open&&typeof d.close==="function")d.close();if(previous?.isConnected)previous.focus()}},[])
 return <dialog ref={ref} className="eq-operation-dialog" aria-labelledby="eq-operation-title" aria-describedby="eq-operation-description" onCancel={e=>{e.preventDefault();onClose()}}><div className="eq-operation-icon" data-success={success}>{success?<ChoiceIcon name="check"/>:<span aria-hidden="true">!</span>}</div><h2 id="eq-operation-title">{success?words.success:words.error}</h2><p id="eq-operation-description" role={success?"status":"alert"}>{message}</p><button type="button" className="eq-user-primary" onClick={onClose}>{words.ok}</button></dialog>
}
