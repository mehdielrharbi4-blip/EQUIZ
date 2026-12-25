"use client"
import { EqSelect } from "@/components/ui/EqSelect"
import {useEffect,useRef,useState} from "react"
import {OrientationPicker} from "./QuizOrientations"
import {ScientificText} from "./ScientificText"
import {displayChoices} from "./choice-display"
import {ChoiceIcon} from "./QuizChoice"
import {chapterApi, chapterPages} from "./chapter-api"
import {PeoplePicker, type Person} from "./ModulePeople"
import {WorkspaceLoading} from "./WorkspaceLoading"
import {Popup} from "./Popup"
import {QuestionEditor,blankQuestion,fromDraft,parseQuestionFile,letters,MAX_QUESTIONS,type AssignmentQuestion,type Source} from "./assignment-questions"
import {readPrefill,clearPrefill} from "./assignment-prefill"
import {convertQuestions} from "./question-converter"
import {AI_JSON_PROMPT,downloadJsonTemplate} from "./questionTemplate"
import {generateOneQuestion} from "./assignment-ai-generation"
import {AestheticDate,AestheticSelect} from "./StatisticsReports"
import "./assignments-form.css"
type Item={publishable?:boolean;kind?:"homework"|"quiz";id:string;title:string;module:string;chapters?:string[];due_at:string;published:boolean;count:number;format:"single"|"multiple";submitted?:boolean;closed?:boolean;score?:number;questions?:Question[];results?:{student__prenom:string;student__nom:string;score:number}[]}
type Question={stem:string;choices:string[];correct?:string[];explanations?:string[];submitted?:string[]}
type Module={id:string;titre:string;orientations?:string[]}
type Chapter={id:string;titre:string}
const DRAFT_KEY="equiz_assignment_draft_v2"
type AiSlot={id:string;chapterId:string;orientation:string;status:"pending"|"done"|"failed"|"manual";error?:string}
type SavedDraft={title?:string;module?:string;selected?:string[];orientations?:string[];difficulty?:string;due?:string;sourceMode?:Source;lists?:Record<Source,AssignmentQuestion[]>;aiTargetCount?:number;aiSlots?:AiSlot[]}
function initialDraft(teacher:boolean):SavedDraft{
 if(!teacher)return {}
 let saved:SavedDraft={}
 try{saved=JSON.parse(window.sessionStorage.getItem(DRAFT_KEY)??"{}")??{}}catch{}
 const prefill=readPrefill()
 if(!prefill)return saved
 const sameModule=saved.module===prefill.moduleId
 const selected=Array.from(new Set([...(sameModule?saved.selected??[]:[]),prefill.chapterId]))
 const lists={manual:sameModule?saved.lists?.manual??[blankQuestion()]:[blankQuestion()],json:sameModule?saved.lists?.json??[]:[],ai:prefill.questions.slice(0,MAX_QUESTIONS).map(fromDraft)}
 return {...saved,module:prefill.moduleId,selected,orientations:[],difficulty:prefill.questions[0]?.difficulty??saved.difficulty,sourceMode:"ai",lists}
}
export function AssignmentsPanel({role,token}:{role:"TEACHER"|"STUDENT";token:string}){
 const teacher=role==="TEACHER",prefix=teacher?"teacher":"student"
 const [initial]=useState(()=>initialDraft(teacher))
 const [orientations,setOrientations]=useState<string[]>(initial.orientations??[])
 const [docsState,setDocsState]=useState<"idle"|"loading"|"ready"|"error">(initial.module?"loading":"idle")
 const [listState,setListState]=useState<"loading"|"ready"|"error">("loading")
 const [items,setItems]=useState<Item[]>([]),[modules,setModules]=useState<Module[]>([]),[docs,setDocs]=useState<Chapter[]>([]),[module,setModule]=useState(initial.module??""),[selected,setSelected]=useState<string[]>(initial.selected??[]),[title,setTitle]=useState(initial.title??""),[due,setDue]=useState(initial.due??""),[difficulty,setDifficulty]=useState(initial.difficulty??"medium"),[detail,setDetail]=useState<Item|null>(null),[answers,setAnswers]=useState<string[][]>([]),[message,setMessage]=useState(""),[busy,setBusy]=useState(false),[allStudents,setAllStudents]=useState(true),[recipients,setRecipients]=useState<Person[]>([])
 const [sourceMode,setSourceMode]=useState<Source>(initial.sourceMode==="manual"?"ai":(initial.sourceMode??"ai"))
 const [lists,setLists]=useState<Record<Source,AssignmentQuestion[]>>(initial.lists??{manual:[blankQuestion()],json:[],ai:[]})
 const [aiTargetCount,setAiTargetCount]=useState(initial.aiTargetCount??5)
 const [dueTime,setDueTime]=useState(initial.due?.slice(11,16)??"")
 const [aiSlots,setAiSlots]=useState<AiSlot[]>(initial.aiSlots??(initial.lists?.ai??[]).map((q,i)=>({id:`saved-${i}`,chapterId:initial.selected?.[0]??"",orientation:q.orientation??"knowledge",status:"done"})))
 const questions=lists[sourceMode]
 function setQuestions(next:AssignmentQuestion[]){setLists(old=>({...old,[sourceMode]:next}))}
 useEffect(()=>{clearPrefill()},[])
 useEffect(()=>{
  if(!teacher)return
  try{window.sessionStorage.setItem(DRAFT_KEY,JSON.stringify({title,module,selected,orientations,difficulty,due,sourceMode,lists,aiTargetCount,aiSlots}))}catch{}
 },[teacher,title,module,selected,orientations,difficulty,due,sourceMode,lists])
 const detailRef=useRef<HTMLDivElement>(null)
const jsonInputRef=useRef<HTMLInputElement>(null)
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
 function setCount(next:number){const safe=Math.max(1,Math.min(MAX_QUESTIONS,Number.isFinite(next)?next:1));setQuestions(safe<=questions.length?questions.slice(0,safe):[...questions,...Array.from({length:safe-questions.length},blankQuestion)])}
 async function importFile(file:File){
  if(file.size>4*1024*1024)throw Error("Le fichier dépasse 4 Mio.")
  const text=await file.text()
  const payload=/\.json$/i.test(file.name)?JSON.parse(text.replace(/^\uFEFF/,"")):{version:1,questions:convertQuestions(file.name,text)}
  setQuestions(parseQuestionFile(payload))
 }
 function removeAiQuestion(index:number){
  setLists(old=>({...old,ai:old.ai.filter((_,i)=>i!==index)}))
  setAiSlots(old=>old.filter((_,i)=>i!==index))
 }
 function addManualAiQuestion(){
  if(lists.ai.length>=MAX_QUESTIONS){setMessage(`Maximum : ${MAX_QUESTIONS} questions.`);return}
  setLists(old=>({...old,ai:[...old.ai,blankQuestion()]}))
  setAiSlots(old=>[...old,{id:`manual-${Date.now()}-${old.length}`,chapterId:selected[0]??"",orientation:orientations[0]??"knowledge",status:"manual"}])
 }
 async function regenerateAiQuestion(index:number){
  const slot=aiSlots[index]
  if(!slot||slot.status==="manual")throw Error("Cette question a été ajoutée manuellement.")
  if(!slot.chapterId)throw Error("Le chapitre de cette question n'est plus défini. Retirez-la puis ajoutez-la de nouveau.")
  setAiSlots(old=>old.map((item,i)=>i===index?{...item,status:"pending",error:undefined}:item))
  try{
   const draft=await generateOneQuestion({token,moduleId:module,chapterId:slot.chapterId,difficulty:difficulty as "easy"|"medium"|"hard",orientation:slot.orientation})
   setLists(old=>({...old,ai:old.ai.map((item,i)=>i===index?fromDraft(draft):item)}))
   setAiSlots(old=>old.map((item,i)=>i===index?{...item,status:"done",error:undefined}:item))
  }catch(error){
   const reason=error instanceof Error?error.message:"Échec de génération."
   setAiSlots(old=>old.map((item,i)=>i===index?{...item,status:"failed",error:reason}:item))
   throw error
  }
 }
 async function generateAiDraft(){
  if(!module||!selected.length)throw Error("Choisissez un module et au moins un chapitre.")
  if(docsState!=="ready")throw Error("Attendez le chargement des chapitres.")
  const orientationPlan=orientations.length?orientations:[allowed[0]??"knowledge"]
  const nextSlots=[...aiSlots]
  const nextQuestions=[...lists.ai]
  while(nextSlots.length<aiTargetCount&&nextSlots.length<MAX_QUESTIONS){
   const i=nextSlots.length
   nextSlots.push({id:`ai-${Date.now()}-${i}`,chapterId:selected[i%selected.length],orientation:orientationPlan[i%orientationPlan.length],status:"pending"})
   nextQuestions.push(blankQuestion())
  }
  setAiSlots(nextSlots)
  setLists(old=>({...old,ai:nextQuestions}))
  let failures=0
  for(let i=0;i<nextSlots.length;i++){
   const slot=nextSlots[i]
   if(slot.status!=="pending")continue
   try{
    const draft=await generateOneQuestion({token,moduleId:module,chapterId:slot.chapterId,difficulty:difficulty as "easy"|"medium"|"hard",orientation:slot.orientation})
    nextQuestions[i]=fromDraft(draft)
    nextSlots[i]={...slot,status:"done",error:undefined}
   }catch(error){
    failures++
    nextSlots[i]={...slot,status:"failed",error:error instanceof Error?error.message:"Échec de génération."}
   }
   setLists(old=>({...old,ai:[...nextQuestions]}))
   setAiSlots([...nextSlots])
  }
  if(failures) setMessage(`${failures} question(s) n'ont pas pu être générées. Vous pouvez relancer uniquement les questions concernées.`)
 }
 const count=questions.length
 const chosen=docs.filter(chapter=>selected.includes(chapter.id))
 const aiReady=sourceMode!=="ai"||(aiSlots.length===count&&aiSlots.every(slot=>slot.status==="done"||slot.status==="manual"))
 const questionsValid=questions.length>0&&questions.every(q=>q.stem.trim().length>0&&q.choices.length===4&&q.choices.every(choice=>choice.trim().length>0)&&!!q.correct)
 const ready=!!selectedModule&&docsState==="ready"&&!!selected.length&&count>0&&orientations.length<=count&&(allStudents||!!recipients.length)&&aiReady&&questionsValid
 async function submit(){
  const payload=questions.map(q=>({stem:q.stem.trim(),choices:q.choices.map(c=>c.trim()),correct:[q.correct],explanations:q.explanations.map(e=>e.trim()||"-"),...(q.orientation?{orientation:q.orientation}:{}),...(q.source?{source:q.source}:{chapter:chosen.length===1?chosen[0].id:q.chapter})}))
  const a=await api<Item>("teacher/assignments/",{title,...(!allStudents?{recipients:recipients.map(person=>person.id)}:{}),due_at:new Date(due).toISOString(),config:{module,chapters:selected,orientations,difficulty,response_format:"single",count,language:"fr",source:sourceMode,questions:payload}})
  setLists({manual:[blankQuestion()],json:[],ai:[]});setTitle("")
  await refresh();await open(a.id)
 }
 const allowed=selectedModule?.orientations??["knowledge"]
 async function run(task:()=>Promise<void>){if(busy)return;setBusy(true);setMessage("");try{await task()}catch(e){setMessage(e instanceof Error?e.message:"Opération impossible.")}finally{setBusy(false)}}
 async function open(id:string){const a=await api(`${prefix}/assignments/${id}/`) as Item;setDetail({...a,questions:a.questions?.map(q=>({...q,choices:displayChoices(q.choices)}))});setAnswers((a.questions??[]).map(()=>[]))}
 function remove(a:Item){if(!confirm(`Archiver « ${a.title} » ? Les remises restent enregistrées.`))return;void run(async()=>{await api(`teacher/assignments/${a.id}/`,{action:"delete"});if(detail?.id===a.id)setDetail(null);await refresh();setMessage("Devoir archivé.")})}
 return <section className={`eq-quiz-form${teacher?" eq-teacher-assignments":""}`}><header className="eq-quiz-heading"><h2>{teacher?"Devoirs obligatoires":"Mes devoirs"}</h2><p>{teacher?"Saisissez, importez ou générez vos questions, puis vérifiez le devoir avant publication.":"Retrouvez les devoirs publiés par vos professeurs."}</p></header>{message&&!detail&&<Popup onClose={()=>setMessage("")}>{message}</Popup>}
 {teacher&&<form className="eq-quiz-card eq-assignment-builder" onSubmit={e=>{e.preventDefault();if(!ready)return;void run(submit)}}>
  <div className="eq-builder-title"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><div><h3>Nouveau devoir</h3><p>Configurez les paramètres, puis vérifiez le brouillon avant de le publier.</p></div></div>
  <div className="eq-builder-section"><h4>Informations du devoir</h4><div className="eq-builder-grid"><label>Titre<input className="eq-builder-input" required maxLength={180} placeholder="Ex. Révision du chapitre 1" value={title} disabled={busy} onChange={e=>setTitle(e.target.value)}/></label><label>Module<EqSelect required value={module} disabled={busy} onChange={e=>{setDocs([]);setSelected([]);setOrientations([]);setLists(old=>({...old,ai:[]}));setAiSlots([]);setAiTargetCount(5);setRecipients([]);setAllStudents(true);setDocsState("loading");setModule(e.target.value)}}><option value="">Choisir un module</option>{modules.map(m=><option key={m.id} value={m.id}>{m.titre}</option>)}</EqSelect></label></div></div>
  {selectedModule?<>
   <div className="eq-builder-section"><h4>Chapitres</h4>
    {docsState==="loading"?<WorkspaceLoading label="Chargement des chapitres." compact/>:docsState==="error"?<p role="alert">Chapitres indisponibles.</p>:!docs.length?<p>Aucun chapitre dans ce module.</p>:<fieldset className="eq-builder-documents" disabled={busy}><div className="eq-chapter-pills">{docs.map(chapter=>{const isChecked=selected.includes(chapter.id);return <label key={chapter.id} className="eq-chapter-pill" data-selected={isChecked}><input type="checkbox" checked={isChecked} onChange={event=>setSelected(old=>event.target.checked?[...old,chapter.id]:old.filter(id=>id!==chapter.id))}/><span className="eq-chapter-pill-check" aria-hidden="true">{isChecked?"✓":""}</span><span>{chapter.titre}</span></label>})}</div></fieldset>}
   </div>
   <div className="eq-builder-section"><h4>Destinataires</h4><label className="v8-field" style={{display:"flex",flexDirection:"column",gap:"6px"}}><EqSelect value={allStudents?"all":"selected"} onChange={event=>setAllStudents(event.target.value==="all")}><option value="all">Tous les étudiants du module</option><option value="selected">Étudiants sélectionnés</option></EqSelect></label>
    {!allStudents&&<PeoplePicker token={token} scope={`module=${module}`} kind="recipients" label="Étudiants du module" value={recipients} onChange={setRecipients}/>}
   </div>
   <div className="eq-builder-section"><h4>Orientations pédagogiques</h4><fieldset className="eq-builder-disabled" disabled={busy}><OrientationPicker allowed={allowed} value={orientations} onChange={setOrientations} hideLegend/></fieldset></div>
   <div className="eq-builder-section"><h4>Modalités et échéance</h4><div className="eqrow"><label className="eqfield"><span className="eqlabel">Difficulté</span><EqSelect disabled={busy} value={difficulty} onChange={e=>setDifficulty(e.target.value)}><option value="easy">Facile</option><option value="medium">Intermédiaire</option><option value="hard">Difficile</option></EqSelect></label>{sourceMode==="manual"&&<label>Nombre de questions<input type="number" required min={1} max={MAX_QUESTIONS} disabled={busy} value={count} onChange={event=>setCount(Number(event.target.value))}/></label>}<div className="eqfield"><span className="eqlabel">Échéance</span><fieldset disabled={busy} className="eqdue-row"><AestheticDate value={due.slice(0,10)} locale="fr" onChange={day=>setDue(day?`${day}T${dueTime||"23:59"}`:"")}/><div className="eqtime"><AestheticSelect value={dueTime} disabled={busy} placeholder="23:59 (par défaut)" options={Array.from({length:48},(_,i)=>{const time=`${String(Math.floor(i/2)).padStart(2,"0")}:${i%2?"30":"00"}`;return {id:time,title:time}})} onChange={time=>{setDueTime(time);if(due)setDue(`${due.slice(0,10)}T${time||"23:59"}`)}}/></div></fieldset></div></div></div>
   <div className="eq-builder-section">
    <h4>Source des questions</h4>
    <div style={{marginBottom:"12px"}}><EqSelect value={sourceMode} disabled={busy} onChange={event=>{setSourceMode(event.target.value as Source);setMessage("")}}><option value="json">Fichier JSON</option><option value="ai">Généré par IA</option></EqSelect></div>
    {sourceMode==="json"&&<section className="eqgen"><h3 className="eqgen-title">Fichier JSON</h3><div className="eqjson"><button type="button" className="eqgen-btn" disabled={busy} onClick={()=>jsonInputRef.current?.click()}>Choisir un fichier .json</button><div className="eqlinks"><button type="button" className="eqlink" onClick={downloadJsonTemplate}>Modèle JSON</button><button type="button" className="eqlink" onClick={()=>{void navigator.clipboard.writeText(AI_JSON_PROMPT)}}>Copier le prompt IA</button></div>{lists.json.length>0&&<span className="eqjson-status" role="status">{lists.json.length} question(s) importée(s)</span>}</div><input ref={jsonInputRef} type="file" className="eq-json-file-hidden" accept=".json,application/json" disabled={busy} onChange={event=>{const file=event.target.files?.[0];event.target.value="";if(file)void run(()=>importFile(file))}}/><p className="eqgen-help">Importez un fichier .json de 4 Mio maximum. Rien n&apos;est enregistré avant « Préparer le devoir ».</p></section>}
    {sourceMode==="ai"&&<section className="eqgen"><h3 className="eqgen-title">G&eacute;n&eacute;r&eacute; par IA</h3><div className="eqgen-row"><div className="eqgen-field"><label className="eqgen-label" htmlFor="eq-ai-count">Nombre de questions <span>({1} &agrave; {MAX_QUESTIONS})</span></label><input id="eq-ai-count" type="number" className="eqgen-input" min={1} max={MAX_QUESTIONS} value={aiTargetCount} disabled={busy} onChange={event=>{const raw=Number(event.target.value);setAiTargetCount(Number.isFinite(raw)?Math.max(1,Math.min(MAX_QUESTIONS,Math.trunc(raw))):1)}}/></div><button type="button" className="eqgen-btn" disabled={busy||!title.trim()||!selectedModule||docsState!=="ready"||!selected.length||!due||(!allStudents&&!recipients.length)||!(aiTargetCount>=1&&aiTargetCount<=MAX_QUESTIONS)||(orientations.length>aiTargetCount)||(aiSlots.length>=aiTargetCount&&aiSlots.every(slot=>slot.status!=="pending"))} onClick={()=>void run(generateAiDraft)}>Générer les questions</button></div><p className="eqgen-help">Les questions arrivent une par une. Vous pouvez les modifier ou relancer individuellement celles qui &eacute;chouent. Rien n&apos;est enregistr&eacute; avant &laquo;&nbsp;Pr&eacute;parer le devoir&nbsp;&raquo;.</p></section>}
    <div style={{display:"flex",flexDirection:"column",gap:"14px"}}>
      {questions.map((question,idx)=>{
       const slot=sourceMode==="ai"?aiSlots[idx]:undefined
       const removeQuestion=sourceMode==="ai"?()=>removeAiQuestion(idx):sourceMode==="json"?()=>setQuestions(questions.filter((_,j)=>j!==idx)):undefined
       if(sourceMode==="ai"&&slot&&(slot.status==="pending"||(!question.stem.trim()&&slot.status==="failed"))){
        return <div key={slot.id} style={{border:"1px solid #e2e8f0",borderRadius:"14px",padding:"14px",background:"#f8fafc",display:"flex",flexDirection:"column",gap:"8px"}}>
         <strong>Question {idx+1} / {count}</strong>
         <span>{slot.status==="pending"?"Génération en cours…":"Échec : "+(slot.error??"Génération impossible.")}</span>
         {slot.status==="failed"&&<button type="button" className="eq-user-secondary" disabled={busy} onClick={()=>void run(()=>regenerateAiQuestion(idx))}>Réessayer cette question</button>}
         <button type="button" className="eq-user-secondary" disabled={busy} onClick={()=>removeAiQuestion(idx)}>Retirer</button>
        </div>
       }
       return <div key={slot?.id??idx} style={{display:"flex",flexDirection:"column",gap:"8px"}}>
        <QuestionEditor question={question} index={idx} total={count} chapters={chosen}
         onChange={next=>setQuestions(questions.map((item,j)=>j===idx?next:item))}
         onRemove={removeQuestion}/>
        {sourceMode==="ai"&&slot&&slot.status!=="manual"&&<div style={{display:"flex",alignItems:"center",gap:"10px",flexWrap:"wrap"}}>
         <button type="button" className="eq-user-secondary" disabled={busy} onClick={()=>void run(()=>regenerateAiQuestion(idx))}>Régénérer cette question</button>
         {slot.status==="failed"&&<span role="alert">{slot.error}</span>}
        </div>}
       </div>
      })}
    </div>
   </div>
  </>:<p className="eq-builder-placeholder">Choisissez un module pour afficher ses chapitres et les orientations pédagogiques autorisées.</p>}
  <div className="eq-builder-footer"><button className="eq-user-primary" disabled={busy||!title.trim()||!due||!ready} type="submit">{busy?"Préparation…":"Préparer le devoir"}</button></div>
 </form>}
 <div className="eq-assignment-list"><div className="eq-list-heading"><h3>{teacher?"Vos devoirs":"Devoirs publiés"}</h3><button className="eq-user-secondary" disabled={busy} onClick={()=>void run(refresh)}>Actualiser</button></div>{listState==="loading"?<WorkspaceLoading label="Chargement des devoirs…"/>:listState==="error"&&!items.length?<p className="eq-quiz-note" role="alert">Devoirs indisponibles. Réessayez avec Actualiser.</p>:items.length?items.map(a=><article key={a.id} className="eq-assignment-card"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><div className="eq-assignment-copy"><span className="eq-session-eyebrow">{a.module}</span><h3>{a.title}</h3>{a.kind==="quiz"&&<p>Quiz</p>}{!!a.chapters?.length&&<p>{a.chapters.join(" · ")}</p>}<p>{a.count} questions · Échéance : {new Date(a.due_at).toLocaleString("fr")}</p></div><div className="eq-assignment-actions"><span className="eq-status-chip" data-done={a.submitted||a.closed}>{teacher?(a.published?"Publié":"Brouillon"):a.submitted?"Remis":a.closed?"Terminé":"À faire"}</span><button className="eq-user-primary" disabled={busy} onClick={()=>{void run(()=>open(a.id))}}>{teacher?"Ouvrir":a.submitted||a.closed?"Consulter":"Commencer"}</button>{teacher&&<button type="button" className="eq-user-secondary eq-delete-assignment" disabled={busy} onClick={()=>remove(a)}>Supprimer</button>}</div></article>):<div className="eq-empty-state"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><h3>Aucun devoir pour le moment</h3><p>{teacher?"Préparez votre premier devoir ci-dessus.":"Les devoirs publiés par vos professeurs apparaîtront ici."}</p></div>}</div>
 {detail&&<div ref={detailRef} className="eq-assignment-workspace" role="region" aria-label={detail.title}>
  <header className="eq-assignment-detail-head"><div className="eq-assignment-detail-title"><div className="eq-assignment-detail-top"><span className="eq-session-eyebrow">{detail.module}</span><span className="eq-status-chip">{detail.closed?"Clôturé":detail.published?"Publié":"Brouillon"}</span></div><h2>{detail.title}</h2><p>{detail.count} questions · {teacher?(detail.published?"Devoir publié":"Vérification du brouillon"):detail.submitted?"Devoir remis":"Devoir obligatoire"}</p></div></header>
  {message&&<Popup onClose={()=>setMessage("")}>{message}</Popup>}
  {teacher&&!detail.published&&!detail.publishable&&<p role="status">{detail.closed?"Échéance dépassée : ce brouillon ne peut plus être publié.":"Ancien brouillon conservé en lecture seule. Créez un nouveau devoir."}</p>}
  {detail.submitted&&!detail.closed&&<div className="eq-empty-state"><span className="eq-hub-icon"><ChoiceIcon name="check"/></span><h3>Devoir remis</h3><p>La correction sera disponible après l’échéance.</p></div>}
  {detail.closed&&!detail.submitted&&!teacher&&<p>Échéance dépassée.</p>}{detail.score!==undefined&&<p className="eq-assignment-feedback">Résultat : {detail.score}/{detail.count} · {Math.round(2000*detail.score/detail.count)/100}/20</p>}
  {!teacher&&!detail.closed&&!detail.submitted&&detail.questions&&<div className="eq-assignment-progress"><span>{answers.filter(a=>a.length>0).length}/{detail.count} réponses renseignées</span><progress max={detail.count} value={answers.filter(a=>a.length>0).length}/></div>}
  {detail.questions?.map((q,i)=>{const taking=!teacher&&!detail.submitted&&!detail.closed;const shown=displayChoices(q.choices);return <article className="eq-assignment-question" key={i}>
   <div className="eq-assignment-question-head"><span className="eq-question-number">{String(i+1).padStart(2,"0")}</span><div><h3>Question {i+1}</h3><p>{taking?"Choisissez une réponse":"Correction et propositions"}</p></div></div>
   <><div className="eq-assignment-stem"><ScientificText text={q.stem}/></div><div className="eq-assignment-options">{shown.map((c,j)=>{const correct=q.correct?.includes(letters[j])??false,selected=answers[i]?.includes(letters[j])??false;return <label className="eq-assignment-option" key={j} data-selected={taking&&selected} data-correct={correct}>
    {taking&&<input type={detail.format==="single"?"radio":"checkbox"} name={`answer-${detail.id}-${i}`} checked={selected} disabled={busy} onChange={()=>setAnswers(old=>old.map((a,k)=>i!==k?a:detail.format==="single"?[letters[j]]:a.includes(letters[j])?a.filter(v=>v!==letters[j]):[...a,letters[j]]))}/>}<span className="eq-option-letter">{letters[j]}</span><span className="eq-assignment-option-text"><ScientificText text={c}/>{correct&&<small>Bonne réponse</small>}{q.submitted?.includes(letters[j])&&<small>Votre choix</small>}</span></label>})}</div>{q.explanations?.filter(e=>e!=="-"&&e.trim()).slice(0,1).map((e,j)=><div className="eq-assignment-explanation" key={j}><strong>Justification</strong><ScientificText text={e}/></div>)}</>
  </article>})}
  {teacher&&!!detail.results?.length&&<section className="eq-assignment-question"><h3>Résultats</h3>{detail.results.map((r,i)=><p key={i}>{r.student__prenom} {r.student__nom} : {r.score}/{detail.count}</p>)}</section>}
  <footer className="eq-assignment-footer">{teacher&&detail.publishable&&<button className="eq-user-primary" disabled={busy} onClick={()=>{if(confirm("Publier ce devoir ?"))void run(async()=>{await api(`teacher/assignments/${detail.id}/`,{action:"publish"});await refresh();await open(detail.id)})}}>Publier</button>}
  {!teacher&&!detail.closed&&!detail.submitted&&detail.questions&&<button className="eq-user-primary" disabled={busy} onClick={()=>{if(confirm("Remettre définitivement le devoir ?"))void run(async()=>{await api(`student/assignments/${detail.id}/`,{answers});await refresh();await open(detail.id)})}}>Remettre le devoir</button>}
  <button className="eq-user-secondary" disabled={busy} onClick={()=>{setDetail(null)}}>Fermer</button></footer>
 </div>}
 </section>
}
