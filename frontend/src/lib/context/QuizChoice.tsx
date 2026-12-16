"use client"
import type {ReactNode} from "react"
const paths:Record<string,string>={
 book:"M3 5h6a3 3 0 0 1 3 3v13a3 3 0 0 0-3-3H3z M21 5h-6a3 3 0 0 0-3 3v13a3 3 0 0 1 3-3h6z",
 calculation:"M5 3h14v18H5z M8 7h8 M8 11h2 M14 11h2 M8 15h2 M14 15h2 M8 18h2 M14 18h2",
 analysis:"M3 19h18 M5 15l5-5 4 3 6-8 M15 5h5v5",
 application:"M9 18h6 M10 22h4 M9 15c0-3-4-3-4-8a7 7 0 0 1 14 0c0 5-4 5-4 8z",
 code:"m8 6-6 6 6 6 m8-12 6 6-6 6 M14 3l-4 18",
 grammar:"M4 20l4-1L21 6l-3-3L5 16z M15 6l3 3",
 vocabulary:"M3 5h11 M8 3v2 M5 5c0 6 4 9 8 10 M12 5c0 6-4 10-9 12 M13 21l4-10 4 10 M14 18h6",
 reading:"M5 3h14v18H5z M8 7h8 M8 11h8 M8 15h5",
 single:"M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M8 12l3 3 5-6",
 multiple:"M3 4h6v6H3z M3 14h6v6H3z M13 7h8 M13 17h8 M4 6l2 2 4-4",
 easy:"M4 20v-5h4v5z M10 20V9h4v11 M16 20V3h4v17",
 medium:"M4 20v-5h4v5z M10 20V9h4v11z M16 20V3h4v17",
 hard:"M4 20v-5h4v5z M10 20V9h4v11z M16 20V3h4v17z",
 assignment:"M7 4H4v17h16V4h-3 M8 2h8v5H8z M8 12l2 2 5-5 M8 18h8",
 training:"M12 2l2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z",
 folder:"M3 5h7l2 3h9v13H3z",
 document:"M5 2h9l5 5v15H5z M14 2v6h5 M8 12h8 M8 16h8",
 arrow:"M4 12h16m-6-6 6 6-6 6",
 check:"m5 12 4 4 10-10"
}
export function ChoiceIcon({name}:{name:string}){return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]??paths.book}/></svg>}
export function QuizChoice({label,detail,icon,selected,onClick,children}:{label:string;detail?:string;icon?:string;selected:boolean;onClick:()=>void;children?:ReactNode}){
 return <button type="button" className="eq-choice-card" aria-pressed={selected} onClick={onClick}><span className="eq-choice-icon">{children??<ChoiceIcon name={icon??"book"}/>}</span><span className="eq-choice-copy"><strong>{label}</strong>{detail&&<small>{detail}</small>}</span><span className="eq-choice-check"><ChoiceIcon name="check"/></span></button>
}
export function QuizStep({number,title,description,children}:{number:number;title:string;description?:string;children:ReactNode}){return <section className="eq-quiz-card eq-config-step"><div className="eq-step-heading"><span className="eq-step-number">{String(number).padStart(2,"0")}</span><div><h3>{title}</h3>{description&&<p>{description}</p>}</div></div>{children}</section>}
