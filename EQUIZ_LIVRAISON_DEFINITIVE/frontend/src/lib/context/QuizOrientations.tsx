"use client"
import {QuizChoice} from "./QuizChoice"
export const orientationLabels:Record<string,string>={knowledge:"Connaissances et concepts",calculation:"Calcul et résolution",analysis:"Analyse et raisonnement",application:"Application et interprétation",code:"Algorithmique et programmation",grammar:"Grammaire et syntaxe",vocabulary:"Vocabulaire et traduction",reading_comprehension:"Compréhension de texte"}
export function defaultOrientations(icon:string):string[]{
 if (["🇫🇷","🇬🇧","🇪🇸","🇨🇳"].includes(icon)) return ["grammar","vocabulary","reading_comprehension"]
 if(icon==="📖")return ["knowledge","analysis","reading_comprehension"]
 if(icon==="💻")return ["knowledge","calculation","analysis","application","code"]
 if(icon==="📚")return ["knowledge","analysis","application","reading_comprehension"]
 return ["knowledge","calculation","analysis","application"]
}
const icons:Record<string,string>={knowledge:"book",calculation:"calculation",analysis:"analysis",application:"application",code:"code",grammar:"grammar",vocabulary:"vocabulary",reading_comprehension:"reading"}
export function OrientationPicker({allowed,value,onChange,hideLegend=false}:{allowed:string[];value:string[];onChange:(v:string[])=>void;hideLegend?:boolean}){
 return <fieldset className="eq-orientation-picker"><legend className={hideLegend?"sr-only":"eq-choice-legend"}>Orientations pédagogiques</legend><div className="eq-choice-grid">{allowed.filter(id=>id in orientationLabels).map(id=><QuizChoice key={id} label={orientationLabels[id]} icon={icons[id]} selected={value.includes(id)} onClick={()=>onChange(value.includes(id)?value.filter(v=>v!==id):[...value,id])}/>)}</div><p className="eq-selection-hint">{!value.length?"Sélectionnez au moins une orientation.":value.length>1?`${value.length} orientations sélectionnées · Mode mixte` :"1 orientation sélectionnée"}</p></fieldset>
}
