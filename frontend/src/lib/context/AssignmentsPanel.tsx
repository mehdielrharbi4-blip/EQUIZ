"use client"
import { EqSelect } from "@/components/ui/EqSelect"
import {useEffect,useRef,useState} from "react"
import {OrientationPicker, orientationLabels} from "./QuizOrientations"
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
const orientLabelMap: Record<string, string> = Object.fromEntries(
  Object.entries(orientationLabels).map(([k, v]) => [k.toLowerCase(), v])
);
function formatOrientation(raw: string): string {
  const key = String(raw || "").trim().toLowerCase();
  if (!key) return "";
  return orientLabelMap[key] ?? orientationLabels[raw] ?? raw;
}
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
 const [bankQuestions,setBankQuestions]=useState<{id:string;chapterId:string;chapterTitle:string;stem:string;choices:string[];correct:string[];explanations:string[];difficulty:string;orientation:string}[]>([]);
 const [bankLoading,setBankLoading]=useState(false);
 const [selectedBankIds,setSelectedBankIds]=useState<string[]>([]);
 const [sourceMode,setSourceMode]=useState<"bank"|"manual">("bank");
 const [manualQuestions,setManualQuestions]=useState<{stem:string;choices:string[];correct:string;explanation:string}[]>(()=>Array.from({length:10},()=>({stem:"",choices:["","","",""],correct:"A",explanation:""})));
 useEffect(()=>{
  if(!teacher||!module||!selected.length||sourceMode!=="bank"){setBankQuestions([]);return}
  let cancelled=false
  setBankLoading(true)
  Promise.all(selected.map(async cid=>{
    const chTitle=docs.find(d=>d.id===cid)?.titre||"Chapitre"
    try{
      const rows=await chapterPages<Record<string,unknown>>(token,`teacher/modules/${module}/chapters/${cid}/bank/`)
      return rows.map((q,idx)=>({
        id:String(q.id||`${cid}-${idx}`),
        chapterId:cid,
        chapterTitle:chTitle,
        stem:String(q.stem||q.enonce||""),
        choices:Array.isArray(q.choices)?q.choices.map(String):[],
        correct:Array.isArray(q.correct)?q.correct.map(String):["A"],
        explanations:Array.isArray(q.explanations)?q.explanations.map(String):["-","-","-","-"],
        difficulty:String(q.difficulty||"medium"),
        orientation:String(q.orientation||q.question_type||"knowledge"),
      }))
    }catch{return []}
  })).then(lists=>{
    if(!cancelled){setBankQuestions(lists.flat());setBankLoading(false)}
  })
  return ()=>{cancelled=true}
 },[teacher,module,selected,docs,sourceMode,token])
 
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem("equiz_assignment_draft_v1");
      if (!raw) return;
      const d = JSON.parse(raw);
      if (typeof d.title === "string") setTitle(d.title);
      if (typeof d.module === "string" && d.module) setModule(d.module);
      if (Array.isArray(d.selected)) setSelected(d.selected);
      if (Array.isArray(d.orientations)) setOrientations(d.orientations);
      if (typeof d.difficulty === "string") setDifficulty(d.difficulty);
      if (typeof d.count === "number") setCount(d.count);
      if (typeof d.due === "string") setDue(d.due);
      if (d.sourceMode === "bank" || d.sourceMode === "manual") setSourceMode(d.sourceMode);
      if (Array.isArray(d.selectedBankIds)) setSelectedBankIds(d.selectedBankIds);
      if (Array.isArray(d.manualQuestions)) setManualQuestions(d.manualQuestions);
    } catch {}
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem("equiz_assignment_draft_v1", JSON.stringify({
        title, module, selected, orientations, difficulty, count, due, sourceMode, selectedBankIds, manualQuestions
      }));
    } catch {}
  }, [title, module, selected, orientations, difficulty, count, due, sourceMode, selectedBankIds, manualQuestions]);

 const filteredBankQuestions=bankQuestions.filter(q=>{
  const matchDiff=!difficulty||q.difficulty===difficulty
  const matchOrient=!orientations.length||orientations.includes(q.orientation)
  return matchDiff&&matchOrient
 })
 function syncManualCount(next:number){const safe=Math.max(1,Math.min(30,Number.isFinite(next)?next:1));setCount(safe);setManualQuestions(old=>{if(old.length===safe)return old;if(old.length>safe)return old.slice(0,safe);return [...old,...Array.from({length:safe-old.length},()=>({stem:"",choices:["","","",""],correct:"A",explanation:""}))]})}
 const allowed=selectedModule?.orientations??["knowledge"]
 async function run(task:()=>Promise<void>){if(busy)return;setBusy(true);setMessage("");try{await task()}catch(e){setMessage(e instanceof Error?e.message:"Opération impossible.")}finally{setBusy(false)}}
 async function open(id:string){const a=await api(`${prefix}/assignments/${id}/`) as Item;setDetail({...a,questions:a.questions?.map(q=>({...q,choices:displayChoices(q.choices)}))});setAnswers((a.questions??[]).map(()=>[]))}
 function remove(a:Item){if(!confirm(`Archiver « ${a.title} » ? Les remises restent enregistrées.`))return;void run(async()=>{await api(`teacher/assignments/${a.id}/`,{action:"delete"});if(detail?.id===a.id)setDetail(null);await refresh();setMessage("Devoir archivé.")})}
 return <section className={`eq-quiz-form${teacher?" eq-teacher-assignments":""}`}><header className="eq-quiz-heading"><h2>{teacher?"Devoirs obligatoires":"Mes devoirs"}</h2><p>{teacher?"Préparez un devoir à partir des banques de chapitre et vérifiez-le avant publication.":"Retrouvez les devoirs publiés par vos professeurs."}</p></header>{message&&!detail&&<div role="alert" style={{margin:"12px 0",padding:"12px 14px",borderRadius:"12px",border:"1px solid #fecaca",background:"#fef2f2",color:"#991b1b",display:"flex",alignItems:"center",justifyContent:"space-between",gap:"12px",flexWrap:"wrap",fontSize:"0.9rem"}}><span>{message}</span>{sourceMode==="bank"&&/banque|question|insuffisant|aucun/i.test(message)&&<button type="button" onClick={()=>{setSourceMode("manual");syncManualCount(count);setMessage("")}} style={{background:"#fff",border:"1px solid #fca5a5",color:"#991b1b",borderRadius:"8px",padding:"6px 10px",fontSize:"0.82rem",fontWeight:600,cursor:"pointer"}}>Rédiger manuellement</button>}</div>}
 {teacher&&<form className="eq-quiz-card eq-assignment-builder" onSubmit={e=>{e.preventDefault();if(!selectedModule||docsState!=="ready"||!selected.length||orientations.length>count||(!allStudents&&!recipients.length))return;void run(async()=>{const a=await api<Item>("teacher/assignments/",{title,...(!allStudents?{recipients:recipients.map(person=>person.id)}:{}),due_at:new Date(due).toISOString(),config:{module,chapters:selected,orientations,difficulty,response_format:"single",count,language:"fr",source:sourceMode==="manual"?"manual":"selected",manual_questions:sourceMode==="manual"?manualQuestions.map((q,idx)=>({id:`manual-${idx+1}`,stem:q.stem.trim(),choices:q.choices.map(c=>c.trim()),correct:[q.correct],explanations:letters.map(()=>q.explanation.trim()||"-")})):filteredBankQuestions.filter(q=>selectedBankIds.includes(q.id)).slice(0,count)}});await refresh();await open(a.id)})}}>
  <div className="eq-builder-title"><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><div><h3>Nouveau devoir</h3><p>Configurez les paramètres, puis vérifiez le brouillon avant de le publier.</p></div></div>
  <div className="eq-builder-section"><h4>Informations du devoir</h4><div className="eq-builder-grid"><label>Titre<input required maxLength={180} placeholder="Ex. Révision du chapitre 1" value={title} disabled={busy} onChange={e=>setTitle(e.target.value)}/></label><label>Module<EqSelect required value={module} disabled={busy} onChange={e=>{setDocs([]);setSelected([]);setOrientations([]);setRecipients([]);setAllStudents(true);setDocsState("loading");setModule(e.target.value)}}><option value="">Choisir un module</option>{modules.map(m=><option key={m.id} value={m.id}>{m.titre}</option>)}</EqSelect></label></div></div>
  {selectedModule?<>
   <div className="eq-builder-section"><h4>Chapitres</h4>
    {docsState==="loading"?<WorkspaceLoading label="Chargement des chapitres." compact/>:docsState==="error"?<p role="alert">Chapitres indisponibles.</p>:!docs.length?<p>Aucun chapitre dans ce module.</p>:<fieldset className="eq-builder-documents" disabled={busy}><div className="eq-chapter-pills">{docs.map(chapter=>{const isChecked=selected.includes(chapter.id);return <label key={chapter.id} className="eq-chapter-pill" data-selected={isChecked}><input type="checkbox" checked={isChecked} onChange={event=>setSelected(old=>event.target.checked?[...old,chapter.id]:old.filter(id=>id!==chapter.id))}/><span className="eq-chapter-pill-check" aria-hidden="true">{isChecked?"✓":""}</span><span>{chapter.titre}</span></label>})}</div></fieldset>}
   </div>
   <div className="eq-builder-section"><h4>Destinataires</h4><label className="v8-field" style={{display:"flex",flexDirection:"column",gap:"6px"}}><span>Affecter à</span><EqSelect value={allStudents?"all":"selected"} onChange={event=>setAllStudents(event.target.value==="all")}><option value="all">Tous les étudiants du module</option><option value="selected">Étudiants sélectionnés</option></EqSelect></label>
    {!allStudents&&<PeoplePicker token={token} scope={`module=${module}`} kind="recipients" label="Étudiants du module" value={recipients} onChange={setRecipients}/>}
   </div>
   <div className="eq-builder-section"><h4>Orientations pédagogiques</h4><fieldset className="eq-builder-disabled" disabled={busy}><OrientationPicker allowed={allowed} value={orientations} onChange={setOrientations} hideLegend/></fieldset></div>
   <div className="eq-builder-section"><h4>Modalités et échéance</h4><div className="eq-builder-grid eq-builder-options"><label>Difficulté<EqSelect disabled={busy} value={difficulty} onChange={e=>setDifficulty(e.target.value)}><option value="easy">Facile</option><option value="medium">Intermédiaire</option><option value="hard">Difficile</option></EqSelect></label><label>Nombre de questions<input type="number" required min={Math.max(1,orientations.length)} max={30} disabled={busy} value={count} onChange={event=>syncManualCount(Number(event.target.value))}/></label><label>Échéance<input type="datetime-local" required disabled={busy} value={due} onChange={e=>setDue(e.target.value)}/></label></div></div>
   <div className="eq-builder-section">
    <h4>Source des questions</h4>
    <div style={{display:"flex",flexWrap:"wrap",gap:"8px",marginBottom:sourceMode==="manual"?"12px":"0"}}>
      <button type="button" className="eq-pill-btn" aria-pressed={sourceMode==="bank"} onClick={()=>{setSourceMode("bank");setMessage("")}}>Depuis la banque</button>
      <button type="button" className="eq-pill-btn" aria-pressed={sourceMode==="manual"} onClick={()=>{setSourceMode("manual");syncManualCount(count);setMessage("")}}>Rédiger manuellement</button>
    </div>
    {sourceMode==="bank" ? (
      <div style={{marginTop:"12px",display:"flex",flexDirection:"column",gap:"10px"}}>
        <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",flexWrap:"wrap",gap:"8px",fontSize:"0.85rem",color:"#475569"}}>
          <span>{filteredBankQuestions.length} question(s) disponible(s) pour ce filtre</span>
          <strong style={{color:selectedBankIds.filter(id=>filteredBankQuestions.some(q=>q.id===id)).length===count?"#16a34a":"#2563eb"}}>
            {selectedBankIds.filter(id=>filteredBankQuestions.some(q=>q.id===id)).length} / {count} sélectionnée(s)
          </strong>
        </div>
        {bankLoading ? (
          <WorkspaceLoading label="Chargement des questions de la banque…" compact/>
        ) : !filteredBankQuestions.length ? (
          <div style={{padding:"14px",borderRadius:"12px",border:"1px dashed #cbd5e1",background:"#f8fafc",fontSize:"0.88rem",color:"#475569",display:"flex",alignItems:"center",justifyContent:"space-between",gap:"12px",flexWrap:"wrap"}}>
            <span>Aucune question ne correspond à cette orientation et cette difficulté dans les chapitres choisis.</span>
            <button type="button" onClick={()=>{setSourceMode("manual");syncManualCount(count);setMessage("")}} style={{background:"#fff",border:"1px solid #cbd5e1",borderRadius:"8px",padding:"6px 10px",fontSize:"0.82rem",fontWeight:600,color:"#0f172a",cursor:"pointer"}}>Rédiger manuellement</button>
          </div>
        ) : (
          <div style={{display:"flex",flexDirection:"column",gap:"8px",maxHeight:"380px",overflowY:"auto",paddingRight:"4px"}}>
            {filteredBankQuestions.map(q=>{
              const checked=selectedBankIds.includes(q.id)
              return (
                <label key={q.id} style={{display:"flex",alignItems:"flex-start",gap:"10px",padding:"12px",borderRadius:"12px",border:checked?"1.5px solid #2563eb":"1px solid #e2e8f0",background:checked?"#eff6ff":"#fff",cursor:"pointer",transition:"all 0.15s ease"}}>
                  <input type="checkbox" checked={checked} onChange={e=>setSelectedBankIds(old=>e.target.checked?(old.length<count?[...old,q.id]:old):old.filter(id=>id!==q.id))} style={{marginTop:"3px"}}/>
                  <div style={{flex:1,minWidth:0,display:"flex",flexDirection:"column",gap:"6px"}}>
                    <div style={{fontSize:"0.9rem",color:"#0f172a",fontWeight:500}}><ScientificText text={q.stem}/></div>
                    <div style={{display:"flex",flexWrap:"wrap",gap:"6px"}}>
                      <span style={{fontSize:"0.72rem",padding:"2px 8px",borderRadius:"999px",background:"#f1f5f9",color:"#334155",fontWeight:600}}>{q.chapterTitle}</span>
                      <span style={{fontSize:"0.72rem",padding:"2px 8px",borderRadius:"999px",background:"#e0f2fe",color:"#0369a1",fontWeight:600}}>{formatOrientation(q.orientation)}</span>
                      <span style={{fontSize:"0.72rem",padding:"2px 8px",borderRadius:"999px",background:q.difficulty==="hard"?"#fee2e2":q.difficulty==="easy"?"#dcfce7":"#fef3c7",color:q.difficulty==="hard"?"#991b1b":q.difficulty==="easy"?"#166534":"#92400e",fontWeight:600}}>{q.difficulty==="easy"?"Facile":q.difficulty==="hard"?"Difficile":"Intermédiaire"}</span>
                    </div>
                  </div>
                </label>
              )
            })}
          </div>
        )}
      </div>
    ) : (
      <div style={{display:"flex",flexDirection:"column",gap:"14px",marginTop:"12px"}}>
        {manualQuestions.map((q,idx)=>(
          <div key={idx} style={{border:"1px solid #e2e8f0",borderRadius:"14px",padding:"14px",background:"#f8fafc",display:"flex",flexDirection:"column",gap:"10px"}}>
            <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",gap:"8px"}}>
              <strong style={{fontSize:"0.9rem",color:"#0f172a"}}>Question {idx+1} / {manualQuestions.length}</strong>
              <span style={{fontSize:"0.75rem",color:"#64748b"}}>Saisie manuelle</span>
            </div>
            <label style={{display:"flex",flexDirection:"column",gap:"4px",fontSize:"0.85rem",fontWeight:500}}>
              Énoncé
              <textarea required rows={2} maxLength={4000} placeholder="Écrivez l'énoncé de la question..." value={q.stem} onChange={e=>setManualQuestions(old=>old.map((it,j)=>j===idx?{...it,stem:e.target.value}:it))} style={{borderRadius:"10px",border:"1px solid #cbd5e1",padding:"8px 10px",background:"#fff"}} />
            </label>
            <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(200px,1fr))",gap:"8px"}}>
              {letters.map((letter,ci)=>(
                <label key={letter} style={{display:"flex",flexDirection:"column",gap:"4px",fontSize:"0.82rem",fontWeight:500}}>
                  Proposition {letter}
                  <input required maxLength={2000} placeholder={`Choix ${letter}`} value={q.choices[ci]} onChange={e=>setManualQuestions(old=>old.map((it,j)=>j===idx?{...it,choices:it.choices.map((c,k)=>k===ci?e.target.value:c)}:it))} style={{borderRadius:"10px",border:"1px solid #cbd5e1",padding:"7px 10px",background:"#fff"}} />
                </label>
              ))}
            </div>
            <div style={{display:"grid",gridTemplateColumns:"180px 1fr",gap:"10px",alignItems:"end"}}>
              <label style={{display:"flex",flexDirection:"column",gap:"4px",fontSize:"0.82rem",fontWeight:500}}>
                Bonne réponse
                <EqSelect value={q.correct} onChange={e=>setManualQuestions(old=>old.map((it,j)=>j===idx?{...it,correct:e.target.value}:it))}>
                  {letters.map(letter=><option key={letter} value={letter}>{letter}</option>)}
                </EqSelect>
              </label>
              <label style={{display:"flex",flexDirection:"column",gap:"4px",fontSize:"0.82rem",fontWeight:500}}>
                Explication (optionnel)
                <input maxLength={4000} placeholder="Justification affichée après l'échéance" value={q.explanation} onChange={e=>setManualQuestions(old=>old.map((it,j)=>j===idx?{...it,explanation:e.target.value}:it))} style={{borderRadius:"10px",border:"1px solid #cbd5e1",padding:"7px 10px",background:"#fff"}} />
              </label>
            </div>
          </div>
        ))}
      </div>
    )}
   </div>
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
