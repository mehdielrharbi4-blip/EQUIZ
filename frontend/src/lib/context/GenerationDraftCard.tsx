"use client"

import { useState, type FormEvent } from "react"
import type { Draft, Job } from "./rag-api"
import { SourceExcerpt } from "./SourceExcerpt"
import { isRtl, tRag, type Locale, type RagTranslationKey } from "../i18n/translations"

const LETTERS: readonly ("A" | "B" | "C" | "D")[] = ["A", "B", "C", "D"]

type GenerationDraftCardProps = {
  draft: Draft
  locale: Locale
  onChange: (draft: Draft) => void
  onAccept: () => void
  onReject: () => void
  onRegenerate: () => void
}

function difficultyLabel(difficulty: Draft["difficulty"], locale: Locale) {
  return tRag(locale, `rag.difficulty.${difficulty}` as RagTranslationKey)
}

function orientationLabel(orientation: string, locale: Locale) {
  const key = `rag.orientation.${orientation}` as RagTranslationKey
  const translated = tRag(locale, key)
  return translated === key ? orientation : translated
}

export function GenerationDraftCard({
  draft,
  locale,
  onChange,
  onAccept,
  onReject,
  onRegenerate,
}: GenerationDraftCardProps) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  const [editing, setEditing] = useState(false)
  const [showExplanations, setShowExplanations] = useState(false)
  const [localDraft, setLocalDraft] = useState<Draft>(draft)

  function openEdit() {
    setLocalDraft({
      ...draft,
      choices: [...draft.choices] as Draft["choices"],
      explanations: [...draft.explanations] as Draft["explanations"],
    })
    setEditing(true)
  }

  function saveEdit(event: FormEvent) {
    event.preventDefault()
    onChange({
      ...localDraft,
      difficulty: draft.difficulty,
      orientation: draft.orientation,
    })
    setEditing(false)
  }

  function updateChoice(index: number, value: string) {
    const next = [...localDraft.choices] as Draft["choices"]
    next[index] = value
    setLocalDraft({ ...localDraft, choices: next })
  }

  function updateExplanation(index: number, value: string) {
    const next = [...localDraft.explanations] as Draft["explanations"]
    next[index] = value
    setLocalDraft({ ...localDraft, explanations: next })
  }

  return (
    <article
      className="eq-rag-card"
      dir={dir}
      aria-label={tRag(locale, "rag.draftLabel")}
    >
      <header className="eq-rag-card-head">
        <div className="eq-rag-badges">
          <span className="eq-rag-pill" data-kind="difficulty">
            {difficultyLabel(draft.difficulty, locale)}
          </span>
          <span className="eq-rag-pill" data-kind="orientation">
            {orientationLabel(draft.orientation, locale)}
          </span>
          {draft.flags.map(flag => (
            <span
              key={flag}
              className="eq-rag-flag"
              data-flag={flag}
              title={tRag(locale, `rag.flags.${flag}.hint` as RagTranslationKey)}
            >
              {tRag(locale, `rag.flags.${flag}` as RagTranslationKey)}
            </span>
          ))}
        </div>

        {!editing && (
          <button
            type="button"
            className="eq-pill-btn eq-rag-edit-trigger"
            onClick={openEdit}
          >
            {tRag(locale, "rag.actions.edit")}
          </button>
        )}
      </header>

      {editing ? (
        <form className="eq-question-editor eq-rag-editor" onSubmit={saveEdit}>
          <label className="v8-field">
            {tRag(locale, "rag.edit.stem")}
            <textarea
              required
              rows={3}
              maxLength={400}
              value={localDraft.stem}
              onChange={event => setLocalDraft({ ...localDraft, stem: event.target.value })}
            />
          </label>

          {LETTERS.map((letter, index) => (
            <div className="eq-choice-grid" key={letter}>
              <label className="v8-field">
                {tRag(locale, "rag.edit.choice")} {letter}
                <input
                  required
                  maxLength={200}
                  value={localDraft.choices[index]}
                  onChange={event => updateChoice(index, event.target.value)}
                />
              </label>
              <label className="v8-field">
                {tRag(locale, "rag.edit.explanation")} {letter}
                <input
                  required
                  maxLength={300}
                  value={localDraft.explanations[index]}
                  onChange={event => updateExplanation(index, event.target.value)}
                />
              </label>
            </div>
          ))}

          <label className="v8-field">
            {tRag(locale, "rag.edit.correct")}
            <select
              value={localDraft.correct}
              onChange={event =>
                setLocalDraft({ ...localDraft, correct: event.target.value as Draft["correct"] })
              }
            >
              {LETTERS.map(letter => (
                <option key={letter} value={letter}>
                  {letter}
                </option>
              ))}
            </select>
          </label>

          <div className="eq-rag-actions">
            <button type="submit" className="eq-pill-btn eq-rag-btn-primary">
              {tRag(locale, "rag.actions.save")}
            </button>
            <button
              type="button"
              className="eq-pill-btn eq-rag-btn-neutral"
              onClick={() => setEditing(false)}
            >
              {tRag(locale, "rag.actions.cancel")}
            </button>
          </div>
        </form>
      ) : (
        <>
          <h3 className="eq-rag-stem">{draft.stem}</h3>

          <ul className="eq-rag-choices">
            {LETTERS.map((letter, index) => {
              const isCorrect = draft.correct === letter
              const explanation = draft.explanations[index]
              return (
                <li
                  key={letter}
                  className="eq-rag-choice"
                  data-correct={isCorrect}
                >
                  <span className="eq-rag-choice-letter" aria-hidden="true">
                    {letter}
                  </span>
                  <div className="eq-rag-choice-body">
                    <span className="eq-rag-choice-text">
                      {draft.choices[index]}
                    </span>
                    {isCorrect && (
                      <span className="eq-rag-correct-tag">
                        {tRag(locale, "rag.correctAnswer")}
                      </span>
                    )}
                    {showExplanations && (
                      <p className="eq-rag-explanation">
                        {explanation && explanation !== "-"
                          ? explanation
                          : tRag(locale, "rag.explanations.none")}
                      </p>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>

          <div className="eq-rag-toggle-row">
            <button
              type="button"
              className="eq-pill-btn eq-rag-toggle-btn"
              aria-expanded={showExplanations}
              onClick={() => setShowExplanations(prev => !prev)}
            >
              {tRag(
                locale,
                showExplanations ? "rag.explanations.hide" : "rag.explanations.show",
              )}
            </button>
          </div>

          <SourceExcerpt source={draft.source} locale={locale} />

          <footer className="eq-rag-actions">
            <button
              type="button"
              className="eq-pill-btn eq-rag-btn-accept"
              onClick={onAccept}
            >
              {tRag(locale, "rag.actions.accept")}
            </button>
            <button
              type="button"
              className="eq-pill-btn eq-rag-btn-reject"
              onClick={onReject}
            >
              {tRag(locale, "rag.actions.reject")}
            </button>
            <button
              type="button"
              className="eq-pill-btn eq-rag-btn-neutral"
              onClick={onRegenerate}
            >
              {tRag(locale, "rag.actions.regenerate")}
            </button>
          </footer>
        </>
      )}
    </article>
  )
}

export function GenerationDraftSkeleton({
  locale,
  count = 2,
}: {
  locale: Locale
  count?: number
}) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  return (
    <div
      className="eq-rag-skeleton-list"
      dir={dir}
      role="status"
      aria-live="polite"
      aria-label={tRag(locale, "rag.state.loading")}
    >
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="eq-rag-card eq-rag-skeleton-card" aria-hidden="true">
          <div className="eq-rag-skeleton-row">
            <span className="eq-rag-shimmer eq-rag-shimmer-pill" />
            <span className="eq-rag-shimmer eq-rag-shimmer-pill" />
          </div>
          <span className="eq-rag-shimmer eq-rag-shimmer-title" />
          <div className="eq-rag-skeleton-grid">
            <span className="eq-rag-shimmer eq-rag-shimmer-choice" />
            <span className="eq-rag-shimmer eq-rag-shimmer-choice" />
            <span className="eq-rag-shimmer eq-rag-shimmer-choice" />
            <span className="eq-rag-shimmer eq-rag-shimmer-choice" />
          </div>
          <span className="eq-rag-shimmer eq-rag-shimmer-source" />
        </div>
      ))}
    </div>
  )
}

export function GenerationProgressState({
  progress,
  locale,
  onCancel,
}: {
  progress: Job["progress"]
  locale: Locale
  onCancel?: () => void
}) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  const requested = Math.max(1, progress.requested)
  const completed = Math.min(requested, progress.done + progress.failed)
  const percent = Math.round((completed / requested) * 100)

  return (
    <section
      className="eq-rag-state eq-rag-progress-card"
      dir={dir}
      aria-live="polite"
    >
      <div className="eq-rag-progress-head">
        <div>
          <h3>{tRag(locale, "rag.state.generating")}</h3>
          <p>
            {tRag(locale, "rag.state.progress", {
              done: progress.done,
              requested: progress.requested,
            })}
            {progress.failed > 0 && (
              <span className="eq-rag-progress-failed">
                {" · "}
                {tRag(locale, "rag.state.failedCount", { failed: progress.failed })}
              </span>
            )}
          </p>
        </div>
        {onCancel && (
          <button
            type="button"
            className="eq-pill-btn eq-rag-btn-neutral"
            onClick={onCancel}
          >
            {tRag(locale, "rag.actions.cancel")}
          </button>
        )}
      </div>

      <div
        className="eq-rag-progress-track"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={progress.requested}
        aria-valuenow={completed}
      >
        <div
          className="eq-rag-progress-fill"
          style={{ width: `${percent}%` }}
        />
      </div>
    </section>
  )
}

export function GenerationEmptyState({ locale }: { locale: Locale }) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  return (
    <section className="eq-rag-state" dir={dir}>
      <h3>{tRag(locale, "rag.state.empty.title")}</h3>
      <p>{tRag(locale, "rag.state.empty.description")}</p>
    </section>
  )
}

export function GenerationErrorState({
  code,
  locale,
  onRetry,
}: {
  code: "LLM_UNAVAILABLE" | "NO_INDEXED_DOCUMENT" | string
  locale: Locale
  onRetry?: () => void
}) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  const known = code === "LLM_UNAVAILABLE" || code === "NO_INDEXED_DOCUMENT"
  const titleKey = known ? (`rag.error.${code}.title` as RagTranslationKey) : "rag.error.GENERIC.title"
  const descKey = known
    ? (`rag.error.${code}.description` as RagTranslationKey)
    : "rag.error.GENERIC.description"

  return (
    <section className="eq-rag-state eq-rag-error-card" dir={dir} role="alert">
      <h3>{tRag(locale, titleKey)}</h3>
      <p>{tRag(locale, descKey)}</p>
      {onRetry && (
        <button
          type="button"
          className="eq-pill-btn eq-rag-btn-primary"
          onClick={onRetry}
        >
          {tRag(locale, "rag.error.retry")}
        </button>
      )}
    </section>
  )
}
