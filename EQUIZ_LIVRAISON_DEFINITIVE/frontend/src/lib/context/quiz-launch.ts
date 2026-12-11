export type QuizConfig = {
  response_format: "single"
  module: string
  chapters: string[]
  documents: string[]
  orientations?: string[]
  difficulty: string
  count: number
  language?: "fr" | "en" | "ar"
}

const orientationIds=["knowledge","calculation","analysis","application","code","grammar","vocabulary","reading_comprehension"]
function validOrientations(v:unknown,count:number){return v===undefined||(Array.isArray(v)&&v.length>0&&v.length<=count&&v.every(o=>orientationIds.includes(o))&&new Set(v).size===v.length)}

const launchKey = "equiz.pending-quiz.v1"

const draftKey = "equiz.quiz-config.v1"

// Only the selection is stored. Never store a token, lease, questions or answers.
export function openQuiz(owner: string, config: QuizConfig, navigate: (path: string) => void) {
  if (!validOrientations(config.orientations,config.count)||![5,10,15,20].includes(config.count) || config.response_format!=="single" || !["easy","medium","hard"].includes(config.difficulty) ||
      (config.language !== undefined && config.language !== "fr")) return false
  try {
    const launch = Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, "0")).join("")
    const value = JSON.stringify({ owner, config, launch })
    sessionStorage.setItem(draftKey, value)
    sessionStorage.setItem(launchKey, value)
    navigate(`/student/quiz/session?launch=${launch}`)
    return true
  } catch {
    try { sessionStorage.removeItem(launchKey) } catch { /* storage unavailable */ }
    return false
  }
}

export function readDraft(owner: string): QuizConfig | null {
  return readConfig(owner, draftKey, false)
}

export function consumeLaunch(owner: string, launch: string): QuizConfig | null {
  if (!/^[a-f0-9]{32}$/.test(launch)) return null
  return readConfig(owner, launchKey, true, launch)
}

function readConfig(owner: string, key: string, consume: boolean, launch?: string): QuizConfig | null {
  try {
    const raw = sessionStorage.getItem(key)
    if (!raw) return null
    const data = JSON.parse(raw)
    if (consume && data.launch !== launch) return null
    if (consume) sessionStorage.removeItem(key)
    const config = data?.config
    if (data.owner !== owner || !config || !validOrientations(config.orientations,config.count)||![5,10,15,20].includes(config.count) || config.response_format!=="single" || !["easy","medium","hard"].includes(config.difficulty) ||
        (config.language !== undefined && config.language !== "fr") ||
        config.response_format!=="single" || typeof config.module !== "string" ||
        !["easy","medium","hard","progressive"].includes(config.difficulty) ||
        ![config.chapters,config.documents].every(
          list => Array.isArray(list) && list.length && list.every(id => typeof id === "string")
        )) return null
    return config
  } catch {
    return null
  }
}

// Recovery before the attempt opens: selection and opaque job ID only.
const recoveryKey = "equiz.generation-recovery.v1"
export type GenerationRecovery = {owner:string; launch:string; job:string; config:QuizConfig; started:boolean; cancelRequested?:boolean}
export function recoverGeneration(owner:string,launch?:string):GenerationRecovery|null {
  try {
    const r=JSON.parse(sessionStorage.getItem(recoveryKey)??"null") as GenerationRecovery|null
    if(!r||r.owner!==owner||(launch!==undefined&&r.launch!==launch)||!(/^[a-f0-9]{32}$/.test(r.launch))||!(/^[a-f0-9]{32}$/.test(r.job))||typeof r.started!=="boolean"||!r.config||![5,10,15,20].includes(r.config.count)||r.config.response_format!=="single"||!["easy","medium","hard"].includes(r.config.difficulty)||(r.config.language!==undefined&&r.config.language!=="fr")) return null
    return r
  } catch {return null}
}
export function rememberGeneration(r:GenerationRecovery){try{sessionStorage.setItem(recoveryKey,JSON.stringify(r))}catch{/* storage unavailable */}}
export function forgetGeneration(owner:string,launch:string){try{if(recoverGeneration(owner,launch))sessionStorage.removeItem(recoveryKey)}catch{/* storage unavailable */}}
