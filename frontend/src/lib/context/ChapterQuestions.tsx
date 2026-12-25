"use client"

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react"
import {Popup} from "./Popup"
import { EqSelect } from "@/components/ui/EqSelect"
import { useLanguage } from "./LanguageProvider"
import { GenerationDraftCard, GenerationEmptyState, GenerationErrorState, GenerationProgressState } from "./GenerationDraftCard"
import { getIndex, reindex, type Difficulty, type Draft, type IndexResponse } from "./rag-api"
import { savePrefill } from "./assignment-prefill"
import { useGenerationJob } from "./useGenerationJob"
import { orientationLabels } from "./QuizOrientations"
import { tRag, type RagTranslationKey } from "../i18n/translations"

type ChapterQuestionsProps = {
  token: string
  moduleId: string
  chapterId: string
  title: string
  orientations: string[]
  onCreateAssignment?: () => void
}

const difficulties: Difficulty[] = ["easy", "medium", "hard"]

function text(locale: Parameters<typeof tRag>[0], key: RagTranslationKey, vars?: Record<string, string | number>) {
  return tRag(locale, key, vars)
}

export function ChapterQuestions({ token, moduleId, chapterId, title, orientations, onCreateAssignment }: ChapterQuestionsProps) {
  const { locale } = useLanguage()
  const [index, setIndex] = useState<IndexResponse | null>(null)
  const [indexError, setIndexError] = useState<string | null>(null)
  const [indexBusy, setIndexBusy] = useState(true)
  const [orientation, setOrientation] = useState(orientations[0] ?? "knowledge")
  const [difficulty, setDifficulty] = useState<Difficulty>("medium")
  const [count, setCount] = useState(5)
  const [documentIds, setDocumentIds] = useState<string[]>([])
  const [instructions, setInstructions] = useState("")
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [acceptedIds, setAcceptedIds] = useState<string[]>([])
  const [rejectedIds, setRejectedIds] = useState<string[]>([])
  const [notice, setNotice] = useState<string | null>(null)
  const replacementRef = useRef<string | null>(null)
  const { job, busy, error, start, cancel, reset } = useGenerationJob(token)

  useEffect(() => {
    const controller = new AbortController()
    void getIndex(token, moduleId, chapterId, controller.signal).then(result => {
      if (!controller.signal.aborted) {
        setIndex(result)
        setDocumentIds(current => current.length
          ? current.filter(id => result.documents.some(document => document.id === id && document.extraction === "READY"))
          : result.documents.filter(document => document.extraction === "READY").map(document => document.id))
      }
    }).catch(caught => {
      if (!controller.signal.aborted) setIndexError(caught instanceof Error ? caught.message : text(locale, "rag.error.GENERIC.description"))
    }).finally(() => {
      if (!controller.signal.aborted) setIndexBusy(false)
    })
    return () => controller.abort()
  }, [chapterId, locale, moduleId, token])

  const readyDocuments = useMemo(() => index?.documents.filter(document => document.extraction === "READY") ?? [], [index])

  const effectiveOrientation = orientations.includes(orientation) ? orientation : orientations[0] ?? "knowledge"

  useEffect(() => {
    if (!job) return
    const replacementId = replacementRef.current
    if (replacementId && job.drafts.length > 0) {
      const replacement = job.drafts[0]
      setDrafts(current => current.map(draft => draft.draft_id === replacementId ? replacement : draft))
      setAcceptedIds(current => current.filter(id => id !== replacementId))
      setRejectedIds(current => current.filter(id => id !== replacementId))
      if (job.status === "DONE" || job.status === "FAILED" || job.status === "CANCELLED") replacementRef.current = null
      return
    }
    // Keep edits made on drafts already received; only add the new ones.
    setDrafts(current => [...current, ...job.drafts.filter(next => !current.some(draft => draft.draft_id === next.draft_id))])
  }, [job])

  const indexing = index?.documents.some(document => document.extraction === "PENDING") ?? false
  useEffect(() => {
    if (!indexing) return
    const controller = new AbortController()
    const timer = window.setInterval(() => {
      void getIndex(token, moduleId, chapterId, controller.signal).then(result => {
        if (controller.signal.aborted) return
        setIndex(result)
        if (!result.documents.some(document => document.extraction === "PENDING")) {
          setDocumentIds(result.documents.filter(document => document.extraction === "READY").map(document => document.id))
        }
      }).catch(() => {})
    }, 3000)
    return () => { window.clearInterval(timer); controller.abort() }
  }, [indexing, chapterId, moduleId, token])

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setNotice(null)
    replacementRef.current = null
    setDrafts([])
    setAcceptedIds([])
    setRejectedIds([])
    await start({
      module_id: moduleId,
      chapter_id: chapterId,
      count: Math.max(1, Math.min(20, count)),
      difficulty,
      orientation: effectiveOrientation,
      ...(documentIds.length ? { document_ids: documentIds } : {}),
      language: locale,
      instructions: instructions.trim(),
    })
  }

  async function regenerate(draftId: string) {
    const draft = drafts.find(item => item.draft_id === draftId)
    if (!draft) return
    replacementRef.current = draftId
    setNotice(null)
    await start({
      module_id: moduleId,
      chapter_id: chapterId,
      count: 1,
      difficulty: draft.difficulty,
      orientation: draft.orientation,
      ...(documentIds.length ? { document_ids: documentIds } : {}),
      language: locale,
      instructions: instructions.trim(),
    })
  }

  async function reindexChapter() {
    const controller = new AbortController()
    setIndexBusy(true)
    setIndexError(null)
    try {
      await reindex(token, moduleId, chapterId, undefined, controller.signal)
      if (!controller.signal.aborted) {
        setNotice(text(locale, "rag.index.reindexed"))
        const refreshed = await getIndex(token, moduleId, chapterId, controller.signal)
        if (!controller.signal.aborted) setIndex(refreshed)
      }
    } catch (caught) {
      if (!controller.signal.aborted) setIndexError(caught instanceof Error ? caught.message : text(locale, "rag.error.GENERIC.description"))
    } finally {
      if (!controller.signal.aborted) setIndexBusy(false)
    }
  }

  function changeDraft(next: Draft) {
    setDrafts(current => current.map(draft => draft.draft_id === next.draft_id ? next : draft))
  }

  function createAssignment() {
    const questions = drafts.filter(draft => acceptedIds.includes(draft.draft_id))
    savePrefill({ moduleId, chapterId, questions })
    setNotice(text(locale, "rag.assignment.prefilled"))
    onCreateAssignment?.()
  }

  function clearAll() {
    reset()
    replacementRef.current = null
    setDrafts([])
    setAcceptedIds([])
    setRejectedIds([])
    setNotice(null)
  }

  const visibleDrafts = drafts.filter(draft => !rejectedIds.includes(draft.draft_id))
  const selectedCount = acceptedIds.filter(id => drafts.some(draft => draft.draft_id === id)).length
  const terminal = job?.status === "DONE" || job?.status === "FAILED" || job?.status === "CANCELLED"
  const jobError = error || job?.error

  return <section className="v8-card eq-rag-workspace" aria-labelledby="chapter-questions-title">
    <header className="v8-header">
      <div>
        <h3 id="chapter-questions-title">{text(locale, "rag.title")}</h3>
        <p>{title}</p>
        <p className="eq-muted">{text(locale, "rag.subtitle")}</p>
      </div>
    </header>

    <section className="eq-rag-index" aria-labelledby="rag-index-title">
      <div className="v8-header">
        <h4 id="rag-index-title">{text(locale, "rag.index.title")}</h4>
        <button type="button" className="v8-secondary v8-auto" disabled={indexBusy || busy} onClick={() => void reindexChapter()}>
          {text(locale, "rag.index.reindex")}
        </button>
      </div>
      {indexError && <p role="alert">{indexError}</p>}
      {!index && !indexError && <p role="status">{text(locale, "rag.state.loading")}</p>}
      {index?.documents.length ? <ul className="eq-rag-index-list">{index.documents.map(document => <li key={document.id}>
        <span>{document.nom}</span>
        <span className="eq-rag-index-badge" data-state={document.extraction}>{document.extraction}</span>
      </li>)}</ul> : index && <p>{text(locale, "rag.index.empty")}</p>}
    </section>

    <form className="eq-rag-form" onSubmit={event => void generate(event)}>
      <fieldset disabled={busy || indexBusy}>
        <legend>{text(locale, "rag.form.title")}</legend>
        <div className="eq-choice-grid">
          <label className="v8-field">{text(locale, "rag.form.orientation")}
            <EqSelect required value={effectiveOrientation} onChange={event => setOrientation(event.target.value)}>
              {(orientations.length ? orientations : ["knowledge"]).map(value => <option key={value} value={value}>{orientationLabels[value] ?? value}</option>)}
            </EqSelect>
          </label>
          <label className="v8-field">{text(locale, "rag.form.difficulty")}
            <EqSelect value={difficulty} onChange={event => setDifficulty(event.target.value as Difficulty)}>
              {difficulties.map(value => <option key={value} value={value}>{text(locale, `rag.difficulty.${value}` as RagTranslationKey)}</option>)}
            </EqSelect>
          </label>
          <label className="v8-field">{text(locale, "rag.form.count")}
            <input type="number" min={1} max={20} required value={count} onChange={event => setCount(Math.max(1, Math.min(20, Number(event.target.value) || 1)))} />
          </label>
        </div>
        <fieldset className="eq-rag-documents">
          <legend>{text(locale, "rag.form.documents")}</legend>
          {index?.documents.length ? index.documents.map(document => <label key={document.id}>
            <input type="checkbox" checked={documentIds.includes(document.id)} disabled={document.extraction !== "READY"} onChange={event => setDocumentIds(current => event.target.checked ? [...current, document.id] : current.filter(id => id !== document.id))} />
            <span>{document.nom}</span>
            <span className="eq-rag-index-badge" data-state={document.extraction}>{document.extraction}</span>
          </label>) : <p>{text(locale, "rag.index.empty")}</p>}
        </fieldset>
        <label className="v8-field">{text(locale, "rag.form.instructions")}
          <textarea rows={3} maxLength={300} value={instructions} onChange={event => setInstructions(event.target.value)} />
        </label>
        <button type="submit" className="v8-primary v8-auto" disabled={busy || !readyDocuments.length || !effectiveOrientation}>{text(locale, "rag.form.generate")}</button>
      </fieldset>
    </form>

    {busy && job && <GenerationProgressState progress={job.progress} locale={locale} onCancel={() => void cancel()} />}
    {busy && !job && <p role="status">{text(locale, "rag.state.queued")}</p>}
    {jobError && <GenerationErrorState code={job?.error ?? "GENERIC"} locale={locale} />}
    {error && <p role="alert">{error}</p>}
    {terminal && job?.warnings.length ? <ul className="eq-rag-warnings">{job.warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}</ul> : null}

    <section className="eq-rag-drafts" aria-labelledby="rag-drafts-title">
      <div className="v8-header"><h4 id="rag-drafts-title">{text(locale, "rag.drafts.title")}</h4><span>{selectedCount} {text(locale, "rag.drafts.selected")}</span></div>
      {!visibleDrafts.length && !busy ? <GenerationEmptyState locale={locale} /> : <div className="eq-rag-draft-list">{visibleDrafts.map(draft => <div key={draft.draft_id} data-accepted={acceptedIds.includes(draft.draft_id)}>
        <GenerationDraftCard
          draft={draft}
          locale={locale}
          onChange={changeDraft}
          onAccept={() => setAcceptedIds(current => current.includes(draft.draft_id) ? current : [...current, draft.draft_id])}
          onReject={() => { setAcceptedIds(current => current.filter(id => id !== draft.draft_id)); setRejectedIds(current => current.includes(draft.draft_id) ? current : [...current, draft.draft_id]) }}
          onRegenerate={() => void regenerate(draft.draft_id)}
        />
        {acceptedIds.includes(draft.draft_id) && <p className="eq-rag-accepted" role="status">{text(locale, "rag.drafts.accepted")}</p>}
      </div>)}</div>}
    </section>

    {notice && <Popup onClose={() => setNotice(null)}>{notice}</Popup>}
    <footer className="eq-rag-actions">
      <button type="button" className="v8-primary v8-auto" disabled={busy || selectedCount === 0} onClick={createAssignment}>{text(locale, "rag.assignment.button")}</button>
      <button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={clearAll}>{text(locale, "rag.actions.reset")}</button>
    </footer>
  </section>
}
