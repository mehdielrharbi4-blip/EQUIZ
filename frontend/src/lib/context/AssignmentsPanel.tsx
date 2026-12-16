"use client"
import {useEffect,useRef,useState} from "react"
import {OrientationPicker} from "./QuizOrientations"
import {ScientificText} from "./ScientificText"
import {displayChoices} from "./choice-display"
import {ChoiceIcon} from "./QuizChoice"
import {chapterApi, chapterPages} from "./chapter-api"
import {PeoplePicker, type Person} from "./ModulePeople"
import {WorkspaceLoading} from "./WorkspaceLoading"
type Item={bank_based?:boolean;kind?:"homework"|"quiz";id:string;title:string;module:string;chapters?:string[];due_at:string;published:boolean;count:number;format:"single"|"multiple";submitted?:boolean;closed?:boolean;score?:number;questions?:Question[];results?:{student__prenom:string;student__nom:string;score:number}[]}
type Question={stem:string;choices:string[];correct?:string[];explanations?:string[];submitted?:string[]}
type Module={id:string;titre:string;orientations?:string[]}
type Chapter={id:string;titre:string}
const letters=["A","B","C","D"]
export function AssignmentsPanel({role,token}:{role:"TEACHER"|"STUDENT";token:string}){
 const [orientations,setOrientations]=useState<string[]>([])
 const [docsState,setDocsState]=useState<"idle"|"loading"|"ready"|"error">("idle")
 const [listState,setListState]=useState<"loading"|"ready"|"error">("loading")
 const teacher=role==="TEACHER",prefix=teacher?"teacher":"student"
 const [items,setItems]=useState<Item[]>([]),[modules,setModules]=useState<Module[]>([]),[docs,setDocs]=useState<Chapter[]>([]),[module,setModule]=useState(""),[selected,setSelected]=useState<string[]>([]),[title,setTitle]=useState(""),[due,setDue]=useState(""),[difficulty,setDifficulty]=useState("medium"),[count,setCount]=useState(10),[detail,setDetail]=useState<Item|null>(null),[answers,setAnswers]=useState<string[][]>([]),[message,setMessage]=useState(""),[busy,setBusy]=useState(false),[allStudents,setAllStudents]=useState(true),[recipients,setRecipients]=useState<Person[]>([])
 const detailRef=useRef<HTMLDivElement>(null)
 useEffect(()=>{if(detail?.id)detailRef.current?.scrollIntoView?.({block:"start",behavior:"auto"})},[detail?.id])
 function api<T>(path:string,body?:unknown){return chapterApi<T>(token,path,{body})}
 async function refresh(){try{setItems(await api<Item[]>(`${prefix}/assignments/`));setListState("ready")}catch(e){setListState("error");throw e}}
 useEffect(()=>{setListState("loading");refresh().catch(()=>setMessage("Chargement impossible."));if(teacher)chapterPages<Module>(token,"teacher/modules/").then(setModules).catch(()=>setMessage("Modules indisponibles."))},[token,role])
 const selectedModule=modules.find(m=>m.id===module)
 useEffect(()=>{
  if(!teacher||!module)return
  const controller=new AbortController()
  chapterPages<Chapter>(token,`teacher/modules/${module}/chapters/`,controller.signal)
   .then(chapters=>{if(!controller.signal.aborted){setDocs(chapters);setDocsState("ready")}})
   .catch(()=>{if(!controller.signal.aborted)setDocsState("error")})
  return ()=>controller.abort()
 },[teacher,module,token])
 const allowed=selectedModule?.orientations??["knowledge"]
 async function run(task:()=>Promise<void>){if(busy)return;setBusy(true);setMessage("");try{await task()}catch(e){setMessage(e instanceof Error?e.message:"Opération impossible.")}finally{setBusy(false)}}
 async function open(id:string){const a=await api(`${prefix}/assignments/${id}/`) as Item;setDetail({...a,questions:a.questions?.map(q=>({...q,choices:displayChoices(q.choices)}))});setAnswers((a.questions??[]).map(()=>[]))}
 function remove(a:Item){if(!confirm(`Archiver « ${a.title} » ? Les remises restent enregistrées.`))return;void run(async()=>{await api(`teacher/assignments/${a.id}/`,{action:"delete"});if(detail?.id===a.id)setDetail(null);await refresh();setMessage("Devoir archivé.")})}
 return <section className={`eq-quiz-form${teacher?" eq-teacher-assignments":""}`}><header className="eq-quiz-heading"><h2>{teacher?"Devoirs obligatoires":"Mes devoirs"}</h2><p>{teacher?"Préparez un devoir à partir des banques de chapitre et vérifiez-le avant publication.":"Retrouvez les devoirs publiés par vos professeurs."}</p></header>{message&&!detail&&<p role="status" className="eq-quiz-note">{message}</p>}
 {teacher&&<form className="eq-quiz-card eq-assignment-builder" onSubmit={e=>{e.preventDefault();if(!selectedModule||docsState!=="ready"||!selected.length||orientations.length>count||(!allStudents&&!recipients.length))return;void run(async()=>{const a=await api<Item>("teacher/assignments/",{title,...(!allStudents?{recipients:recipients.map(person=>person.id)}:{}),due_at:new Date(due).toISOString(),config:{module,chapters:selected,orientations,difficulty,response_format:"single",count,language:"fr"}});await refresh();await open(a.id)})}}>
  <div className="eq-builder-title"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><div><h3>Nouveau devoir</h3><p>Configurez les paramètres, puis vérifiez le brouillon avant de le publier.</p></div></div>
  <div className="eq-builder-section"><h4>Informations du devoir</h4><div className="eq-builder-grid"><label>Titre<input required maxLength={180} placeholder="Ex. Révision du chapitre 1" value={title} disabled={busy} onChange={e=>setTitle(e.target.value)}/></label><label>Module<select required value={module} disabled={busy} onChange={e=>{setDocs([]);setSelected([]);setOrientations([]);setRecipients([]);setAllStudents(true);setDocsState("loading");setModule(e.target.value)}}><option value="">Choisir un module</option>{modules.map(m=><option key={m.id} value={m.id}>{m.titre}</option>)}</select></label></div></div>
  {selectedModule?<>
   <div className="eq-builder-section"><h4>Chapitres</h4>
    {docsState==="loading"?<WorkspaceLoading label="Chargement des chapitres." compact/>:docsState==="error"?<p role="alert">Chapitres indisponibles.</p>:!docs.length?<p>Aucun chapitre dans ce module.</p>:<fieldset className="eq-builder-documents" disabled={busy}><legend>Banques de questions</legend><div className="eq-chapter-pills">{docs.map(chapter=>{const isChecked=selected.includes(chapter.id);return <label key={chapter.id} className="eq-chapter-pill" data-selected={isChecked}><input type="checkbox" checked={isChecked} onChange={event=>setSelected(old=>event.target.checked?[...old,chapter.id]:old.filter(id=>id!==chapter.id))}/><span className="eq-chapter-pill-check" aria-hidden="true">{isChecked?"✓":""}</span><span>{chapter.titre}</span></label>})}</div></fieldset>}
   </div>
   <div className="eq-builder-section"><h4>Destinataires</h4><label className="v8-field">Affecter à<select value={allStudents?"all":"selected"} onChange={event=>setAllStudents(event.target.value==="all")}><option value="all">Tous les étudiants du module</option><option value="selected">Étudiants sélectionnés</option></select></label>
    {!allStudents&&<PeoplePicker token={token} scope={`module=${module}`} kind="recipients" label="Étudiants du module" value={recipients} onChange={setRecipients}/>}
   </div>
   <div className="eq-builder-section"><h4>Orientations pédagogiques</h4><fieldset className="eq-builder-disabled" disabled={busy}><OrientationPicker allowed={allowed} value={orientations} onChange={setOrientations} hideLegend/></fieldset></div>
   <div className="eq-builder-section"><h4>Modalités et échéance</h4><div className="eq-builder-grid eq-builder-options"><label>Difficulté<select disabled={busy} value={difficulty} onChange={e=>setDifficulty(e.target.value)}><option value="easy">Facile</option><option value="medium">Intermédiaire</option><option value="hard">Difficile</option></select></label><label>Nombre de questions<input type="number" required min={Math.max(1,orientations.length)} max={30} disabled={busy} value={count} onChange={event=>setCount(Number(event.target.value))}/></label><label>Échéance<input type="datetime-local" required disabled={busy} value={due} onChange={e=>setDue(e.target.value)}/></label></div></div>
  </>:<p className="eq-builder-placeholder">Choisissez un module pour afficher ses chapitres et les orientations pédagogiques autorisées.</p>}
  <div className="eq-builder-footer"><span className="eq-muted">{selectedModule?`${selected.length} chapitre(s) · ${orientations.length} orientation(s)`:"Étape 1 : choisir le module"}</span><button className="eq-user-primary" disabled={busy||!title.trim()||!due||!selectedModule||docsState!=="ready"||!selected.length||orientations.length>count||(!allStudents&&!recipients.length)} type="submit">{busy?"Préparation…":"Préparer le devoir"}</button></div>
 </form>}
 <div className="eq-assignment-list"><div className="eq-list-heading"><h3>{teacher?"Vos devoirs":"Devoirs publiés"}</h3><button className="eq-user-secondary" disabled={busy} onClick={()=>void run(refresh)}>Actualiser</button></div>{listState==="loading"?<WorkspaceLoading label="Chargement des devoirs…"/>:listState==="error"&&!items.length?<p className="eq-quiz-note" role="alert">Devoirs indisponibles. Réessayez avec Actualiser.</p>:items.length?items.map(a=><article key={a.id} className="eq-assignment-card"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><div className="eq-assignment-copy"><span className="eq-session-eyebrow">{a.module}</span><h3>{a.title}</h3>{a.kind==="quiz"&&<p>Quiz</p>}{!!a.chapters?.length&&<p>{a.chapters.join(" · ")}</p>}<p>{a.count} questions · Échéance : {new Date(a.due_at).toLocaleString("fr")}</p></div><div className="eq-assignment-actions"><span className="eq-status-chip" data-done={a.submitted||a.closed}>{teacher?(a.published?"Publié":"Brouillon"):a.submitted?"Remis":a.closed?"Terminé":"À faire"}</span><button className="eq-user-primary" disabled={busy} onClick={()=>{void run(()=>open(a.id))}}>{teacher?"Ouvrir":a.submitted||a.closed?"Consulter":"Commencer"}</button>{teacher&&<button type="button" className="eq-user-secondary eq-delete-assignment" disabled={busy} onClick={()=>remove(a)}>Supprimer</button>}</div></article>):<div className="eq-empty-state"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><h3>Aucun devoir pour le moment</h3><p>{teacher?"Préparez votre premier devoir ci-dessus.":"Les devoirs publiés par vos professeurs apparaîtront ici."}</p></div>}</div>
 {detail&&<div ref={detailRef} className="eq-assignment-workspace" role="region" aria-label={detail.title}>
  <header className="eq-assignment-detail-head"><div className="eq-assignment-detail-title"><div className="eq-assignment-detail-top"><span className="eq-session-eyebrow">{detail.module}</span><span className="eq-status-chip">{detail.closed?"Clôturé":detail.published?"Publié":"Brouillon"}</span></div><h2>{detail.title}</h2><p>{detail.count} questions · {teacher?(detail.published?"Devoir publié":"Vérification du brouillon"):detail.submitted?"Devoir remis":"Devoir obligatoire"}</p></div></header>
  {message&&<p className="eq-assignment-feedback" role="status">{message}</p>}
  {teacher&&!detail.published&&!detail.bank_based&&<p role="status">Ancien brouillon conservé en lecture seule. Créez un nouveau devoir à réponse unique.</p>}
  {detail.submitted&&!detail.closed&&<div className="eq-empty-state"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><h3>Devoir remis</h3><p>La correction sera disponible après l’échéance.</p></div>}
  {detail.closed&&!detail.submitted&&!teacher&&<p>Échéance dépassée.</p>}{detail.score!==undefined&&<p className="eq-assignment-feedback">Résultat : {detail.score}/{detail.count} · {Math.round(2000*detail.score/detail.count)/100}/20</p>}
  {!teacher&&!detail.closed&&!detail.submitted&&detail.questions&&<div className="eq-assignment-progress"><span>{answers.filter(a=>a.length>0).length}/{detail.count} réponses renseignées</span><progress max={detail.count} value={answers.filter(a=>a.length>0).length}/></div>}
  {detail.questions?.map((q,i)=>{const taking=!teacher&&!detail.submitted&&!detail.closed;const shown=displayChoices(q.choices);return <article className="eq-assignment-question" key={i}>
   <div className="eq-assignment-question-head"><span className="eq-question-number">{String(i+1).padStart(2,"0")}</span><div><h3>Question {i+1}</h3><p>{taking?"Choisissez une réponse":"Correction et propositions"}</p></div></div>
   <><div className="eq-assignment-stem"><ScientificText text={q.stem}/></div><div className="eq-assignment-options">{shown.map((c,j)=>{const correct=q.correct?.includes(letters[j])??false,selected=answers[i]?.includes(letters[j])??false;return <label className="eq-assignment-option" key={j} data-selected={taking&&selected} data-correct={correct}>
    {taking&&<input type={detail.format==="single"?"radio":"checkbox"} name={`answer-${detail.id}-${i}`} checked={selected} disabled={busy} onChange={()=>setAnswers(old=>old.map((a,k)=>i!==k?a:detail.format==="single"?[letters[j]]:a.includes(letters[j])?a.filter(v=>v!==letters[j]):[...a,letters[j]]))}/>}<span className="eq-option-letter">{letters[j]}</span><span className="eq-assignment-option-text"><ScientificText text={c}/>{correct&&<small>Bonne réponse</small>}{q.submitted?.includes(letters[j])&&<small>Votre choix</small>}</span></label>})}</div>{q.explanations?.filter(e=>e!=="-"&&e.trim()).slice(0,1).map((e,j)=><div className="eq-assignment-explanation" key={j}><strong>Justification</strong><ScientificText text={e}/></div>)}</>
  </article>})}
  {teacher&&!!detail.results?.length&&<section className="eq-assignment-question"><h3>Résultats</h3>{detail.results.map((r,i)=><p key={i}>{r.student__prenom} {r.student__nom} : {r.score}/{detail.count}</p>)}</section>}
  <footer className="eq-assignment-footer">{teacher&&!detail.published&&detail.bank_based&&<button className="eq-user-primary" disabled={busy} onClick={()=>{if(confirm("Publier ce devoir ?"))void run(async()=>{await api(`teacher/assignments/${detail.id}/`,{action:"publish"});await refresh();await open(detail.id)})}}>Publier</button>}
  {!teacher&&!detail.closed&&!detail.submitted&&detail.questions&&<button className="eq-user-primary" disabled={busy} onClick={()=>{if(confirm("Remettre définitivement le devoir ?"))void run(async()=>{await api(`student/assignments/${detail.id}/`,{answers});await refresh();await open(detail.id)})}}>Remettre le devoir</button>}
  <button className="eq-user-secondary" disabled={busy} onClick={()=>{setDetail(null)}}>Fermer</button></footer>
 </div>}
 </section>
}
