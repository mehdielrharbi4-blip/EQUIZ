import { consumeLaunch, recoverGeneration, type QuizConfig } from "./quiz-launch"

type Flight<T> = {config:QuizConfig; controller:AbortController; promise:Promise<T>; users:number; timer?:ReturnType<typeof setTimeout>; settledAt:number|null; claimed:boolean}
const flights=new Map<string,Flight<unknown>>()

// In-flight only, in this document's memory. No persistent tickets or answers.
export function acquireGeneration<T>(owner:string,launch:string,config:QuizConfig|null,
 run:(config:QuizConfig,signal:AbortSignal)=>Promise<T>){
 const key=`${owner}:${launch}`
 let flight=flights.get(key) as Flight<T>|undefined
 if(flight?.claimed)return null
 if(!flight){
  const selection=config??consumeLaunch(owner,launch)??recoverGeneration(owner,launch)?.config
  if(!selection)return null
  const controller=new AbortController()
  const created:Flight<T>={config:selection,controller,users:0,settledAt:null,claimed:false,promise:Promise.resolve().then(()=>run(selection,controller.signal))}
  flight=created
  flights.set(key,created as Flight<unknown>)
  const settle=()=>{created.settledAt=Date.now()}
  void created.promise.then(settle,settle)
 }
 const current=flight
 if(current.timer){clearTimeout(current.timer);current.timer=undefined}
 current.users++
 let released=false
 function discard(){
  if(flights.get(key)!==current)return
  flights.delete(key)
  if(current.settledAt===null)current.controller.abort()
 }
 function release(){
  if(released)return
  released=true
  current.users--
  if(current.users!==0)return
  if(current.claimed){discard();return}
  // Allow a technical remount on the same launch, not a replay after leaving.
  const check=()=>{
   if(current.users!==0 || flights.get(key)!==current)return
   const sameRoute=/^\/student\/quiz\/session\/?$/.test(window.location.pathname) && new URLSearchParams(window.location.search).get("launch")===launch
   if(!sameRoute || (current.settledAt!==null && Date.now()-current.settledAt>5000)){discard();return}
   current.timer=setTimeout(check,500)
  }
  current.timer=setTimeout(check,500)
 }
 function claim(){
  if(released || current.claimed || current.settledAt===null)return false
  current.claimed=true
  return true
 }
 return {config:current.config,promise:current.promise,release,claim}
}

// Explicit navigation away: abandon the browser request, not a promise of server cancellation.
export function leaveGeneration(owner:string,launch:string){
 const key=`${owner}:${launch}`
 const flight=flights.get(key)
 if(!flight)return
 if(flight.timer)clearTimeout(flight.timer)
 flights.delete(key)
 if(flight.settledAt===null)flight.controller.abort()
}
