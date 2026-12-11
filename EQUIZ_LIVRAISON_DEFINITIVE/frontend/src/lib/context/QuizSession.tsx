"use client"

import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { QuizAttemptWorkspace, type AttemptTicket } from "./QuizAttempts"
import { generationCopy, generationError, isTicket } from "./quiz-generation"
import { readDraft, recoverGeneration, rememberGeneration, forgetGeneration, type QuizConfig } from "./quiz-launch"
import { acquireGeneration, leaveGeneration } from "./generation-flight"
import { WorkspaceLoading } from "./WorkspaceLoading"
import { FocusedLoading } from "./SessionLoading"
import { QuizWorkspace } from "./QuizWorkspace"

const endpoint = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/student/quiz/generation/"

export function QuizSession() {
  const {user} = useAuth()
  const {t,direction} = useLanguage()
  const launch = useSearchParams()?.get("launch") ?? ""
  if (user?.role !== "STUDENT" || !user.session?.access_token) return <p role="alert">{t("ui.session_changed")}</p>
  return <main dir={direction} className="eq-content w-full max-w-3xl mx-auto">
    <Generation key={`${user.id}:${launch}`} owner={user.id} token={user.session.access_token} launch={launch} />
  </main>
}

export function QuizSessionLoading({configuration=false}:{configuration?:boolean}) {
  const {locale} = useLanguage()
  return <FocusedLoading label={(configuration?{fr:"Ouverture de la configuration",en:"Opening configuration",ar:"فتح الإعداد"}:{fr:"Ouverture de votre espace",en:"Opening your workspace",ar:"فتح مساحتك"})[locale]} />
}

export function QuizConfigurationPage() {
  const {user} = useAuth()
  const {t,direction,locale} = useLanguage()
  const [busy,setBusy]=useState(false)
  if (user?.role !== "STUDENT" || !user.session?.access_token) return <p role="alert">{t("ui.session_changed")}</p>
  return <main dir={direction} className="eq-content w-full max-w-3xl mx-auto">
    {!busy&&<Link href="/student" className="eq-user-secondary">{generationCopy[locale].dashboard}</Link>}
    <Configuration key={user.id} owner={user.id} token={user.session.access_token} onBusy={setBusy}/>
  </main>
}
function Configuration({owner,token,onBusy}:{owner:string;token:string;onBusy?:(busy:boolean)=>void}) {
  // This client component is also prerendered. Read storage only after mount via a timer.
  const [draft,setDraft] = useState<QuizConfig|null|undefined>(undefined)
  useEffect(()=>{const timer=window.setTimeout(()=>setDraft(readDraft(owner)),0);return ()=>window.clearTimeout(timer)},[owner])
  const {locale}=useLanguage()
  if (draft===undefined) return <WorkspaceLoading label={{fr:"Ouverture de la configuration",en:"Opening configuration",ar:"فتح الإعداد"}[locale]} compact/>
  return <QuizFlow owner={owner} token={token} initialConfig={draft} onBusy={onBusy}/>
}

// Keep the validated source selection mounted; no navigation or fetch on return.
export function QuizFlow({owner,token,initialConfig,onBusy,onHistory}:{owner:string;token:string;initialConfig?:QuizConfig|null;onBusy?:(busy:boolean)=>void;onHistory?:()=>void}) {
  const [launch,setLaunch]=useState<string|null>(null)
  const panel=useRef<HTMLDivElement>(null)
  const launched=useRef(false)
  useEffect(()=>{if(launch||launched.current){panel.current?.focus({preventScroll:true});window.scrollTo({top:0,behavior:"instant"})}},[launch])
  function begin(id:string){launched.current=true;setLaunch(id);onBusy?.(true)}
  useEffect(()=>{const timer=window.setTimeout(()=>{const r=recoverGeneration(owner);if(r){launched.current=true;setLaunch(r.launch);onBusy?.(true)}},0);return()=>window.clearTimeout(timer)},[owner])
  function back(){setLaunch(null);onBusy?.(false)}
  function history(){back();onHistory?.()}
  return <div className="eq-quiz-flow" ref={panel} tabIndex={-1}>
    <div hidden={launch!==null} className="eq-preserved-config"><QuizWorkspace owner={owner} token={token} initialConfig={initialConfig} onLaunch={begin} active={launch===null}/></div>
    {launch!==null&&<Generation key={launch} owner={owner} token={token} launch={launch} onBack={back} onHistory={onHistory?history:undefined}/>}
  </div>
}

type View = {stage:"loading"} | {stage:"cancelled"} | {stage:"failed"; message:keyof typeof generationCopy.fr; retryAt?:number} |
  {stage:"playing"; ticket:AttemptTicket}

export function Generation({owner, token, launch,onBack,onHistory}:{owner:string; token:string; launch:string;onBack?:()=>void;onHistory?:()=>void}) {
  const router = useRouter()
  const history = () => {if(onHistory)onHistory();else router.replace(`/student/quiz/history?completed=${launch}`)}
  const {locale} = useLanguage()
  const copy = generationCopy[locale]
  const [view, setView] = useState<View>({stage:"loading"})
  const [round, setRound] = useState(0)
  const [canCancel,setCanCancel]=useState(false)
  const [cancelling,setCancelling]=useState(false)
  const cancelRef=useRef(false)
  const claimRef=useRef(false)
  const [elapsed, setElapsed] = useState(0)
  const [now, setNow] = useState(0)
  useEffect(() => {
    if(view.stage!=="loading" && view.stage!=="failed")return
    if(view.stage==="failed" && !view.retryAt)return
    const start=Date.now()
    const timer=window.setInterval(()=>{setNow(Date.now());setElapsed(Math.floor((Date.now()-start)/1000))},1000)
    return ()=>window.clearInterval(timer)
  }, [round,view])
  const leaving = useRef(false)
  const finishedRound = useRef(-1)
  const configRef = useRef<QuizConfig | null>(null)
  const tokenRef = useRef(token)
  useEffect(() => { tokenRef.current = token }, [token])

  useEffect(() => {
    let active=true
    let release:(()=>void)|undefined
    // The operation survives a technical remount; a new launch still needs a fresh selection.
    const timer=window.setTimeout(()=>{
      if(finishedRound.current===round){
        setView(old=>old.stage==="playing"?{stage:"failed",message:"uncertain"}:old)
        return
      }
      const operation=acquireGeneration(owner,launch,configRef.current,async(config,signal):Promise<View>=>{
        const saved=round===0?recoverGeneration(owner,launch):null
        const job=saved?.job??(round===0?launch:Array.from(crypto.getRandomValues(new Uint32Array(4)),n=>n.toString(16).padStart(8,"0")).join(""))
        let started=saved?.started??false
        const url=endpoint+job+"/"
        const wantsCancel=()=>cancelRef.current||recoverGeneration(owner,launch)?.cancelRequested===true
        const remember=()=>rememberGeneration({owner,launch,job,config,started,cancelRequested:wantsCancel()})
        remember()
        function failure(status:number,body:{code?:unknown;reason?:unknown;retry_after?:unknown}|null):View {
          const message=status===401||status===403?"auth":status===400?"selection":status===404?"uncertain":generationError(body?.code,body?.reason)
          const delay=typeof body?.retry_after==="number"&&Number.isFinite(body.retry_after)&&body.retry_after>0?Math.min(86400,body.retry_after):0
          forgetGeneration(owner,launch)
          return {stage:"failed",message,retryAt:delay?Date.now()+delay*1000:undefined}
        }
        async function call(path:string,method:"GET"|"POST",body?:object){
          const controller=new AbortController()
          const abort=()=>controller.abort()
          signal.addEventListener("abort",abort,{once:true})
          if(signal.aborted)abort()
          const timeout=window.setTimeout(abort,path.endsWith("/claim/")?60000:20000)
          try {
            const response=await fetch(path,{method,cache:"no-store",redirect:"error",signal:controller.signal,
              headers:{"Content-Type":"application/json",Authorization:`Bearer ${tokenRef.current}`},...(body?{body:JSON.stringify(body)}:{})})
            return {response,body:await response.json().catch(()=>null)}
          }finally{window.clearTimeout(timeout);signal.removeEventListener("abort",abort)}
        }
        function pause(){return new Promise<void>(resolve=>{const end=()=>{window.clearTimeout(timer);signal.removeEventListener("abort",end);resolve()};const timer=window.setTimeout(end,5000);signal.addEventListener("abort",end,{once:true});if(signal.aborted)end()})}
        while(!signal.aborted){
          let result
          const stop=started&&wantsCancel()
          if(stop)setCancelling(true)
          try{result=await call(stop?url+"cancel/":url,stop||!started?"POST":"GET",stop?{}:started?undefined:config)}catch{await pause();continue}
          if(signal.aborted)break
          const {response,body}=result
          if([502,503,504].includes(response.status)&&!body?.code){await pause();continue}
          if(!response.ok)return failure(response.status,body)
          if(body?.state==="cancelled"){forgetGeneration(owner,launch);return {stage:"cancelled"}}
          if(response.status!==202||!body||!["running","ready","claiming","cancelling"].includes(body.state))return failure(409,null)
          started=true
          setCanCancel(body.state!=="claiming")
          if(body.state==="cancelling"){cancelRef.current=true;setCancelling(true)}
          remember()
          if(wantsCancel()){await pause();continue}
          if(body.state==="ready"){
            claimRef.current=true;setCanCancel(false)
            // Issuance is one-shot. Never resume or replay an opened attempt.
            forgetGeneration(owner,launch)
            try{
              const claimed=await call(url+"claim/","POST",{})
              if(!claimed.response.ok){
                if(claimed.response.status===503&&["GENERATOR_BUSY","GENERATOR_CAPACITY"].includes(claimed.body?.code)&&!signal.aborted){
                  claimRef.current=false;setCanCancel(true);remember();await pause();continue
                }
                return failure(claimed.response.status,claimed.body)
              }
              return isTicket(claimed.body,config.count,config.response_format)?{stage:"playing",ticket:claimed.body}:{stage:"failed",message:"uncertain"}
            }catch{return {stage:"failed",message:"uncertain"}}
          }
          await pause()
        }
        return {stage:"failed",message:"uncertain"}
      })
      if(!operation){setView({stage:"failed",message:"missing"});return}
      configRef.current=operation.config
      release=operation.release
      void operation.promise.then(next=>{
        if(!active||leaving.current)return
        if(!operation.claim()){setView({stage:"failed",message:"uncertain"});return}
        finishedRound.current=round
        setNow(Date.now());setView(next)
      })
    },0)
    return ()=>{active=false;window.clearTimeout(timer);release?.()}
  }, [owner, launch, round])

  function returnToConfig(){leaving.current=true;forgetGeneration(owner,launch);leaveGeneration(owner,launch);if(onBack)onBack();else router.replace("/student/quiz/configuration")}
  const stopCopy={
    fr:{button:"Arrêter la génération",confirm:"Arrêter la préparation de ce quiz ?",stopping:"Arrêt en cours…",note:"La préparation de votre quiz est en cours d’arrêt.",done:"Génération arrêtée",back:"Retour à la configuration"},
    en:{button:"Stop generation",confirm:"Stop this generation? Prepared questions will be discarded.",stopping:"Stopping…",note:"The server is stopping the task. A request already sent to a provider may still finish.",done:"Generation stopped",back:"Back to configuration"},
    ar:{button:"إيقاف الإنشاء",confirm:"هل تريد إيقاف الإنشاء؟ ستُحذف الأسئلة التي تم إعدادها.",stopping:"جارٍ الإيقاف…",note:"يوقف الخادم المهمة. قد يكتمل طلب أُرسل بالفعل إلى المزود.",done:"تم إيقاف الإنشاء",back:"العودة إلى الإعداد"},
  }[locale]
  function requestCancel(){
    if(!canCancel||claimRef.current||cancelRef.current||!window.confirm(stopCopy.confirm))return
    cancelRef.current=true;setCancelling(true)
    const saved=recoverGeneration(owner,launch)
    if(saved)rememberGeneration({...saved,cancelRequested:true})
  }
  if(view.stage==="cancelled")return <section className="eq-quiz eq-quiz-card"><h1 role="status">{stopCopy.done}</h1><button type="button" className="eq-user-secondary" onClick={returnToConfig}>{stopCopy.back}</button></section>
  if (view.stage === "playing") return <div key="playing" className="eq-quiz-play"><QuizAttemptWorkspace token={token} ticket={view.ticket} onExit={history}/></div>
  if (view.stage === "loading") {
    const words = {
      fr:{title:"Préparation du quiz",description:"Votre quiz est en cours de préparation à partir des supports sélectionnés.",back:"Retour à la configuration",time:"Temps écoulé",note:"Vous pouvez revenir à votre sélection. Le serveur peut néanmoins terminer la génération en cours.",working:"Préparation en cours",hint:"Le quiz s’ouvrira automatiquement lorsqu’il sera prêt."},
      en:{title:"Preparing your quiz",description:"Your quiz is being prepared from the selected materials.",back:"Back to configuration",time:"Elapsed time",note:"You can return to your selection. The server may still finish the current generation.",working:"Preparation in progress",hint:"The quiz will open automatically when ready."},
      ar:{title:"إعداد الاختبار",description:"يتم إعداد الاختبار انطلاقا من الوثائق المختارة.",back:"العودة إلى الإعداد",time:"الوقت المنقضي",note:"يمكنك العودة إلى اختيارك، لكن قد يكمل الخادم إنشاء الاختبار.",working:"الإعداد جار",hint:"سيفتح الاختبار تلقائيا عند اكتماله."},
    }[locale]
    const clock=`${Math.floor(elapsed/60).toString().padStart(2,"0")}:${(elapsed%60).toString().padStart(2,"0")}`
    return <section className="eq-generation-stage eq-generation-calm">
      <div className="eq-generation-panel">
        <div className="eq-generation-kicker"><span>E-QUIZ</span><span>{words.working}</span></div>
        <div className="eq-generation-mark" aria-hidden="true"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><rect x="7" y="5" width="18" height="23" rx="3"/><path d="M12 11h8M12 16h8M12 21h4"/></svg></div>
        <div role="status" aria-live="polite"><h1>{words.title}</h1><p>{words.description}</p></div>
        <div className="eq-generation-clock"><span>{words.time}</span><strong aria-live="off" dir="ltr">{clock}</strong><p>{words.hint}</p></div>
        <footer><div style={{display:"flex",flexWrap:"wrap",gap:10}}><button type="button" className="eq-user-secondary" disabled={cancelling} onClick={returnToConfig}>{words.back}</button><button type="button" className="eq-user-secondary" style={{color:"var(--eq-danger)",borderColor:"var(--eq-danger)"}} disabled={!canCancel||cancelling} onClick={requestCancel}>{cancelling?stopCopy.stopping:stopCopy.button}</button></div><p className="eq-generation-note" role="status">{cancelling?stopCopy.note:words.note}</p></footer>
      </div>
    </section>
  }
  const retry = !["uncertain","missing","auth","selection","source","quotaDaily","quotaSize","unavailable"].includes(view.message)
  const remaining=view.retryAt?Math.max(0,Math.ceil((view.retryAt-now)/1000)):0
  return <section className="eq-quiz eq-quiz-card" key="failed">
    <h1>{copy.title}</h1><p role="alert">{copy[view.message]}</p>
    <div className="eq-quiz-action">
      {retry && <button className="eq-user-primary" disabled={remaining>0} onClick={() => {cancelRef.current=false;claimRef.current=false;setCanCancel(false);setCancelling(false);setElapsed(0);setView({stage:"loading"}); setRound(n => n+1)}}>{copy.retry}{remaining>0?` (${remaining} s)`:""}</button>}
      {view.message === "uncertain" && <button className="eq-user-secondary" onClick={history}>{copy.history}</button>}
      {onBack?<button type="button" className="eq-user-secondary" onClick={returnToConfig}>{copy.close}</button>:<Link className="eq-user-secondary" href="/student/quiz/configuration">{copy.close}</Link>}
      {!onBack&&<Link className="eq-user-secondary" href="/student">{copy.dashboard}</Link>}
    </div>
  </section>
}
