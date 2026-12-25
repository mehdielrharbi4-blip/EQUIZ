"use client"

import { EqSelect } from "@/components/ui/EqSelect"
import type { Draft } from "./rag-api"

export type Source = "manual" | "json" | "ai"
export type AssignmentQuestion = {
  stem: string
  choices: string[]
  correct: string
  explanations: string[]
  chapter?: string
  orientation?: string
  source?: Draft["source"]
}
type Chapter = { id: string; titre: string }

export const MAX_QUESTIONS = 30
export const letters = ["A", "B", "C", "D"]
export const blankQuestion = (): AssignmentQuestion => ({ stem: "", choices: ["", "", "", ""], correct: "A", explanations: ["", "", "", ""] })

export function fromDraft(draft: Draft): AssignmentQuestion {
  const { stem, choices, correct, explanations, orientation, source } = draft
  return { stem, choices: [...choices], correct, explanations: [...explanations], orientation, source }
}

/** Accepts the E-QUIZ JSON format: {"version": 1, "questions": [...]}. */
export function parseQuestionFile(payload: unknown): AssignmentQuestion[] {
  const file = payload as { version?: unknown; questions?: unknown } | null
  if (file?.version !== 1 || !Array.isArray(file.questions)) throw Error("Format attendu : version 1 et une liste questions.")
  if (!file.questions.length || file.questions.length > MAX_QUESTIONS) throw Error(`Le fichier doit contenir entre 1 et ${MAX_QUESTIONS} questions.`)
  const text = (value: unknown) => typeof value === "string" && value.trim() !== ""
  return file.questions.map((raw, index) => {
    const row = raw as Record<string, unknown>
    const correct = Array.isArray(row?.correct) && row.correct.length === 1 ? row.correct[0] : row?.correct
    if (!row || !text(row.stem) || !Array.isArray(row.choices) || row.choices.length !== 4 || !row.choices.every(text) || !letters.includes(correct as string)) {
      throw Error(`Question ${index + 1} : énoncé, quatre propositions et une bonne réponse sont requis.`)
    }
    const explanations = Array.isArray(row.explanations) ? row.explanations : []
    return { stem: row.stem as string, choices: row.choices as string[], correct: correct as string, explanations: letters.map((_, i) => String(explanations[i] ?? "")) }
  })
}

const field = { display: "flex", flexDirection: "column", gap: "4px", fontSize: "0.85rem", fontWeight: 500 } as const
const input = { borderRadius: "10px", border: "1px solid #cbd5e1", padding: "8px 10px", background: "#fff" } as const

export function QuestionEditor({ question, index, total, chapters, onChange, onRemove }: {
  question: AssignmentQuestion
  index: number
  total: number
  chapters: Chapter[]
  onChange: (question: AssignmentQuestion) => void
  onRemove?: () => void
}) {
  const replace = (list: string[], at: number, value: string) => list.map((item, i) => i === at ? value : item)
  return <div style={{ border: "1px solid #e2e8f0", borderRadius: "14px", padding: "14px", background: "#f8fafc", display: "flex", flexDirection: "column", gap: "10px" }}>
    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
      <strong style={{ fontSize: "0.9rem", color: "#0f172a" }}>Question {index + 1} / {total}</strong>
      {question.source
        ? <span style={{ fontSize: "0.75rem", color: "#64748b" }}>{question.source.chapter_title} · {question.source.document_name} · p. {question.source.pages.join(", ")}</span>
        : null}
      {onRemove && <button type="button" className="eq-user-secondary" onClick={onRemove}>Retirer</button>}
    </div>
    {!question.source && chapters.length > 1 && <label style={field}>Chapitre
      <EqSelect required value={question.chapter ?? ""} onChange={event => onChange({ ...question, chapter: event.target.value })}>
        <option value="">Choisir un chapitre</option>
        {chapters.map(chapter => <option key={chapter.id} value={chapter.id}>{chapter.titre}</option>)}
      </EqSelect>
    </label>}
    <label style={field}>Énoncé
      <textarea required rows={2} maxLength={4000} placeholder="Écrivez l'énoncé de la question..." value={question.stem} onChange={event => onChange({ ...question, stem: event.target.value })} style={input} />
    </label>
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))", gap: "8px" }}>
      {letters.map((letter, i) => <div key={letter} style={field}>
        <label style={field}>Proposition {letter}
          <input required maxLength={2000} placeholder={`Choix ${letter}`} value={question.choices[i]} onChange={event => onChange({ ...question, choices: replace(question.choices, i, event.target.value) })} style={input} />
        </label>
        <label style={field}>Explication {letter} (optionnel)
          <input maxLength={4000} value={question.explanations[i] === "-" ? "" : question.explanations[i] ?? ""} onChange={event => onChange({ ...question, explanations: replace(question.explanations, i, event.target.value) })} style={input} />
        </label>
      </div>)}
    </div>
    <label style={field}>Bonne réponse
      <EqSelect value={question.correct} onChange={event => onChange({ ...question, correct: event.target.value })}>
        {letters.map(letter => <option key={letter} value={letter}>{letter}</option>)}
      </EqSelect>
    </label>
  </div>
}
