"use client"

import { useEffect, useRef, useState } from "react"
import { EqSelect } from "@/components/ui/EqSelect"
import { chapterApi, chapterPages } from "./chapter-api"
import { useLanguage } from "./LanguageProvider"
import { OrientationPicker } from "./QuizOrientations"
import { QuizChoice, QuizStep } from "./QuizChoice"
import { QuizAttemptWorkspace, type AttemptTicket } from "./QuizAttempts"
import { WorkspaceLoading } from "./WorkspaceLoading"
import {Popup} from "./Popup"

type Module = { id: string; titre: string; icone: string }
type Options = { chapters: { id: string; titre: string; ready: boolean }[]; orientations: string[] }
type PracticeJob = {
  id: string
  status: "QUEUED" | "RUNNING" | "DONE" | "FAILED" | "CANCELLED"
  error: string | null
  progress: { requested: number; done: number; failed: number }
}

const POLL_MS = 2000
const words = {
  fr: { title: "S’entraîner", intro: "Réglez votre quiz. L’IA le rédige à partir des cours de vos chapitres.", module: "Module", pickModule: "Choisissez un module.", noModule: "Aucun module accessible.", chapters: "Chapitres", pickChapters: "Sélectionnez un ou plusieurs chapitres.", notReady: "Cours pas encore analysé", ready: "Prêt", noneReady: "Aucun chapitre de ce module n’a encore de cours analysé.", settings: "Paramètres", orientationsHint: "Sélectionnez au moins une orientation pédagogique pour activer la génération.", difficulty: "Difficulté", easy: "Facile", medium: "Intermédiaire", hard: "Difficile", count: "Nombre de questions (1 à 20)", generate: "Générer mon quiz", generating: "Génération en cours", waiting: "Cela peut prendre quelques minutes.", cancel: "Annuler", failed: "La génération a échoué. Réessayez.", unavailable: "L’IA locale est injoignable. Réessayez plus tard.", cancelled: "Génération annulée.", retry: "Réessayer", loading: "Chargement…" },
  en: { title: "Practice", intro: "Set up your quiz. The AI writes it from your chapter courses.", module: "Module", pickModule: "Choose a module.", noModule: "No module available.", chapters: "Chapters", pickChapters: "Select one or more chapters.", notReady: "Course not analysed yet", ready: "Ready", noneReady: "No chapter of this module has an analysed course yet.", settings: "Settings", orientationsHint: "Select at least one pedagogical orientation to enable generation.", difficulty: "Difficulty", easy: "Easy", medium: "Intermediate", hard: "Hard", count: "Number of questions (1 to 20)", generate: "Generate my quiz", generating: "Generating", waiting: "This can take a few minutes.", cancel: "Cancel", failed: "Generation failed. Try again.", unavailable: "The local AI is unreachable. Try again later.", cancelled: "Generation cancelled.", retry: "Try again", loading: "Loading…" },
  ar: { title: "تدرّب", intro: "اضبط اختبارك، وسيكتبه الذكاء الاصطناعي انطلاقاً من دروس فصولك.", module: "الوحدة", pickModule: "اختر وحدة.", noModule: "لا توجد وحدة متاحة.", chapters: "الفصول", pickChapters: "اختر فصلاً أو أكثر.", notReady: "لم يُحلَّل الدرس بعد", ready: "جاهز", noneReady: "لا يوجد في هذه الوحدة أي فصل بدرس محلَّل بعد.", settings: "الإعدادات", orientationsHint: "اختر توجهاً تربوياً واحداً على الأقل لتفعيل الإنشاء.", difficulty: "الصعوبة", easy: "سهل", medium: "متوسط", hard: "صعب", count: "عدد الأسئلة (من 1 إلى 20)", generate: "أنشئ اختباري", generating: "جارٍ الإنشاء", waiting: "قد يستغرق ذلك بضع دقائق.", cancel: "إلغاء", failed: "فشل الإنشاء. أعد المحاولة.", unavailable: "تعذّر الوصول إلى الذكاء الاصطناعي المحلي. حاول لاحقاً.", cancelled: "أُلغي الإنشاء.", retry: "إعادة المحاولة", loading: "جارٍ التحميل…" },
} as const

export function StudentQuiz({ token }: { token: string }) {
  const { locale } = useLanguage(), w = words[locale]
  const [modules, setModules] = useState<Module[] | null>(null)
  const [module, setModule] = useState("")
  const [options, setOptions] = useState<{ module: string; data: Options } | null>(null)
  const [chapters, setChapters] = useState<string[]>([])
  const [orientations, setOrientations] = useState<string[]>([])
  const [difficulty, setDifficulty] = useState("medium")
  const [count, setCount] = useState(10)
  const [language, setLanguage] = useState<string>(locale)
  const [jobId, setJobId] = useState<string | null>(null)
  const [job, setJob] = useState<PracticeJob | null>(null)
  const [ticket, setTicket] = useState<AttemptTicket | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [retry, setRetry] = useState(0)
  // The access token may be refreshed during a long generation: keep polling with the latest one.
  const tokenRef = useRef(token)
  useEffect(() => { tokenRef.current = token }, [token])

  useEffect(() => {
    const controller = new AbortController()
    chapterPages<Module>(tokenRef.current, "student/modules/", controller.signal)
      .then(rows => { if (!controller.signal.aborted) setModules(rows) })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    // Resume a generation started before a reload or a navigation.
    chapterApi<{ job: PracticeJob | null }>(tokenRef.current, "student/quiz/generate/", { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted && data?.job) { setJob(data.job); setJobId(data.job.id) } })
      .catch(() => {})
    return () => controller.abort()
  }, [retry])

  useEffect(() => {
    if (!module) return
    const controller = new AbortController()
    chapterApi<Options>(tokenRef.current, `student/quiz/options/${module}/`, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setOptions({ module, data }) })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [module, retry])

  useEffect(() => {
    if (!jobId) return
    const controller = new AbortController()
    let timer: number | undefined
    const stop = (message: string) => { setJobId(null); setJob(null); setError(message) }
    async function poll() {
      try {
        const current = await chapterApi<PracticeJob>(tokenRef.current, `student/quiz/jobs/${jobId}/`, { signal: controller.signal })
        if (controller.signal.aborted) return
        setJob(current)
        if (current.status === "DONE") {
          // Not aborted on unmount on purpose: the server creates the attempt only once.
          const opened = await chapterApi<AttemptTicket>(tokenRef.current, `student/quiz/jobs/${jobId}/attempt/`, { body: {} })
          if (controller.signal.aborted) return
          setTicket(opened); setJobId(null); setJob(null)
        } else if (current.status === "FAILED") stop(current.error === "LLM_UNAVAILABLE" ? w.unavailable : w.failed)
        else if (current.status === "CANCELLED") stop(w.cancelled)
        else timer = window.setTimeout(poll, POLL_MS)
      } catch (err) {
        if (!controller.signal.aborted) stop((err as Error).message)
      }
    }
    timer = window.setTimeout(poll, POLL_MS)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [jobId, w])

  async function generate() {
    if (busy || !chapters.length || !orientations.length) return
    setBusy(true); setError("")
    try {
      const started = await chapterApi<{ job_id: string }>(tokenRef.current, "student/quiz/generate/", {
        body: { module, chapters, orientations, difficulty, count, language },
      })
      setJob(null); setJobId(started.job_id)
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }

  async function cancel() {
    try {
      await chapterApi(tokenRef.current, `student/quiz/jobs/${jobId}/cancel/`, { body: {} })
      setJobId(null); setJob(null); setError(w.cancelled)
    } catch (err) { setError((err as Error).message) }
  }

  if (ticket) return <QuizAttemptWorkspace ticket={ticket} token={token} onExit={() => setTicket(null)} />

  const data = options?.module === module ? options.data : null
  return <section className="eq-quiz eq-quiz-config">
    <header className="eq-quiz-heading"><h2>{w.title}</h2><p>{w.intro}</p></header>
    {error && <Popup onClose={() => setError("")} action={{ label: w.retry, run: () => { setError(""); setRetry(value => value + 1) } }}>{error}</Popup>}
    {jobId ? <div className="eqx-gen" role="status" aria-live="polite"><span className="eqx-spinner" aria-hidden="true"/>
      <h3>{w.generating}</h3>
      
      <p className="eq-muted">{w.waiting}</p>
      <button type="button" className="eqx-cancel" onClick={() => void cancel()}>{w.cancel}</button>
    </div> : !modules ? <WorkspaceLoading label={w.loading} compact /> : !modules.length ? <p>{w.noModule}</p> : <>
      <QuizStep number={1} title={w.module} description={w.pickModule}><div className="eq-choice-grid eq-module-picker">{modules.map(row =>
        <QuizChoice key={row.id} label={row.titre} selected={module === row.id} onClick={() => {
          if (row.id === module) return
          setModule(row.id); setChapters([]); setOrientations([]); setError("")
        }}>{row.icone}</QuizChoice>
      )}</div></QuizStep>
      {module && !data && !error && <WorkspaceLoading label={w.loading} compact />}
      {data && <form className="eq-quiz-form" onSubmit={event => { event.preventDefault(); void generate() }}>
        <fieldset disabled={busy}>
          <QuizStep number={2} title={w.chapters} description={w.pickChapters}>
            <div className="eq-chapter-pills">{data.chapters.map(chapter => {
              const selected = chapters.includes(chapter.id)
              return <label key={chapter.id} className="eq-chapter-pill" data-selected={selected} data-disabled={!chapter.ready}>
                <input type="checkbox" disabled={!chapter.ready} checked={selected} onChange={event => setChapters(previous =>
                  event.target.checked ? [...previous, chapter.id] : previous.filter(id => id !== chapter.id))} />
                <span className="eq-chapter-pill-check" aria-hidden="true">{selected ? "✓" : ""}</span>
                <span className="eq-chapter-pill-body"><strong>{chapter.titre}</strong><small>{chapter.ready ? w.ready : w.notReady}</small></span>
              </label>
            })}</div>
            {!data.chapters.some(chapter => chapter.ready) && <p>{w.noneReady}</p>}
          </QuizStep>
          <QuizStep number={3} title={w.settings} description={w.orientationsHint}>
            <OrientationPicker allowed={data.orientations} value={orientations} onChange={setOrientations} />
            <div className="eq-choice-grid">
              <label className="v8-field">{w.difficulty}<EqSelect value={difficulty} onChange={event => setDifficulty(event.target.value)}>
                <option value="easy">{w.easy}</option><option value="medium">{w.medium}</option><option value="hard">{w.hard}</option>
              </EqSelect></label>
              <label className="v8-field">{w.count}<input required type="number" min={1} max={20} value={count} onChange={event => setCount(Number(event.target.value))} /></label>
              
            </div>
          </QuizStep>
          <button type="submit" className="eq-user-primary" disabled={!chapters.length || !orientations.length || busy}>{w.generate}</button>
        </fieldset>
      </form>}
    </>}
  </section>
}
