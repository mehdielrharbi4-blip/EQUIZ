"use client"
import { EqSelect } from "@/components/ui/EqSelect"

import { useEffect, useState } from "react"
import { chapterApi, chapterPages } from "./chapter-api"
import { OrientationPicker } from "./QuizOrientations"
import { QuizChoice, QuizStep } from "./QuizChoice"
import { WorkspaceLoading } from "./WorkspaceLoading"
import type { AttemptTicket } from "./QuizAttempts"

type Module = { id: string; titre: string; icone: string }
type Chapter = { id: string; titre: string; count: number }
type Options = { chapters: Chapter[]; orientations: string[] }

export function QuizWorkspace({ token, onStart }: { token: string; onStart: (ticket: AttemptTicket) => void }) {
  const [modules, setModules] = useState<Module[] | null>(null)
  const [module, setModule] = useState("")
  const [error, setError] = useState("")
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    chapterPages<Module>(token, "student/modules/", controller.signal)
      .then(rows => { if (!controller.signal.aborted) { setModules(rows); setError("") } })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [token, retry])

  return <section className="eq-quiz eq-quiz-config">
    <header className="eq-quiz-heading"><h2>Configurer un entraînement</h2><p>Choisissez les chapitres sur lesquels vous souhaitez vous entraîner.</p></header>
    {error ? <p role="alert">{error} <button className="v8-secondary v8-auto" onClick={() => setRetry(value => value + 1)}>Réessayer</button></p> :
      !modules ? <WorkspaceLoading label="Chargement des modules…" compact /> : !modules.length ? <p>Aucun module accessible.</p> :
      <QuizStep number={1} title="Module" description="Choisissez un module."><div className="eq-choice-grid eq-module-picker">{modules.map(row =>
        <QuizChoice key={row.id} label={row.titre} selected={module === row.id} onClick={() => setModule(row.id)}>{row.icone}</QuizChoice>
      )}</div></QuizStep>}
    {module && <OptionsForm key={module} token={token} module={module} onStart={onStart} />}
  </section>
}

function OptionsForm({ token, module, onStart }: { token: string; module: string; onStart: (ticket: AttemptTicket) => void }) {
  const [options, setOptions] = useState<Options | null>(null)
  const [chapters, setChapters] = useState<string[]>([])
  const [orientations, setOrientations] = useState<string[]>([])
  const [count, setCount] = useState(10)
  const [difficulty, setDifficulty] = useState("medium")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    chapterApi<Options>(token, `student/quiz/options/${module}/`, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) { setOptions(data); setError("") } })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [token, module, retry])
  async function start() {
    if (busy || !chapters.length) return
    setBusy(true); setError("")
    try {
      const ticket = await chapterApi<AttemptTicket>(token, "student/quiz/start/", { body: { module, chapters, orientations, count, difficulty } })
      onStart(ticket)
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }
  if (!options) return error ? <p role="alert">{error} <button className="v8-secondary v8-auto" onClick={() => setRetry(value => value + 1)}>Réessayer</button></p> :
    <WorkspaceLoading label="Chargement des chapitres…" compact />
  return <form className="eq-quiz-form" onSubmit={event => { event.preventDefault(); void start() }}>
    <fieldset disabled={busy}>
      <QuizStep number={2} title="Chapitres" description="Sélectionnez un ou plusieurs chapitres.">
        <div className="eq-chapter-pills">{options.chapters.map(chapter => {
          const isSelected = chapters.includes(chapter.id)
          return <label key={chapter.id} className="eq-chapter-pill" data-selected={isSelected} data-disabled={!chapter.count}>
            <input type="checkbox" disabled={!chapter.count} checked={isSelected} onChange={event => {
              setError(""); setChapters(previous => event.target.checked ? [...previous, chapter.id] : previous.filter(id => id !== chapter.id))
            }} />
            <span className="eq-chapter-pill-check" aria-hidden="true">{isSelected ? "✓" : ""}</span>
            <span className="eq-chapter-pill-body">
              <strong>{chapter.titre}</strong>
              <small>{chapter.count} question(s)</small>
            </span>
          </label>
        })}</div>
        {!options.chapters.some(chapter => chapter.count) && <p>Aucune question disponible dans les banques de ce module.</p>}
      </QuizStep>
      <QuizStep number={3} title="Paramètres" description="Laissez les orientations vides pour utiliser toutes celles du module.">
        <OrientationPicker allowed={options.orientations} value={orientations} onChange={setOrientations} />
        <div className="eq-bank-choice">
          <label className="v8-field">Difficulté<EqSelect value={difficulty} onChange={event => setDifficulty(event.target.value)}><option value="easy">Facile</option><option value="medium">Intermédiaire</option><option value="hard">Difficile</option></EqSelect></label>
          <label className="v8-field">Nombre de questions<input required type="number" min={Math.max(1, orientations.length)} max={30} value={count} onChange={event => setCount(Number(event.target.value))} /></label>
        </div>
      </QuizStep>
      {error && <p role="alert">{error}</p>}
      <button className="eq-user-primary" disabled={!chapters.length || busy}>{busy ? "Ouverture…" : "Démarrer l’entraînement"}</button>
    </fieldset>
  </form>
}
