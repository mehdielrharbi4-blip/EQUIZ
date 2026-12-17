"use client"
import { EqSelect } from "@/components/ui/EqSelect"

import { useEffect, useState } from "react"
import { chapterApi, type Page } from "./chapter-api"
import { bankLetters, convertBank, type BankInput } from "./bank-converter"
import { orientationLabels } from "./QuizOrientations"
import { WorkspaceLoading } from "./WorkspaceLoading"
import { AI_JSON_PROMPT, downloadJsonTemplate } from "./bankTemplate"

const difficulties = { easy: "Facile", medium: "Intermédiaire", hard: "Difficile" } as const
type Difficulty = keyof typeof difficulties
type Question = Omit<BankInput, "id"> & { id: string; external_id: string; difficulty: Difficulty; orientation: string }
type Batch = { id: number; description: string; expected_count: number; available: number; difficulty: Difficulty; orientation: string }
type Bank = Page<Question> & { total: number; batches?: Batch[] }
const blank = (): BankInput => ({ id: "", stem: "", choices: ["", "", "", ""], correct: ["A"], explanations: ["-", "-", "-", "-"] })
const label = (orientation: string) => orientationLabels[orientation] ?? orientation

function QuestionFields({ value, onChange, manual }: { value: BankInput; onChange: (value: BankInput) => void; manual?: boolean }) {
  return <div className="eq-bank-editor">
    {manual && <label className="v8-field">Identifiant<input required value={value.id} maxLength={64} onChange={event => onChange({ ...value, id: event.target.value })} /></label>}
    <label className="v8-field">Énoncé<textarea required rows={3} maxLength={4000} value={value.stem} onChange={event => onChange({ ...value, stem: event.target.value })} /></label>
    {bankLetters.map((letter, i) => <div className="eq-bank-choice" key={letter}>
      <label className="v8-field">Proposition {letter}<input required maxLength={2000} value={value.choices[i]} onChange={event =>
        onChange({ ...value, choices: value.choices.map((item, j) => i === j ? event.target.value : item) })} /></label>
      <label className="v8-field">Explication {letter}<input required maxLength={4000} value={value.explanations[i]} onChange={event =>
        onChange({ ...value, explanations: value.explanations.map((item, j) => i === j ? event.target.value : item) })} /></label>
    </div>)}
    <label className="v8-field">Bonne réponse<EqSelect value={value.correct[0]} onChange={event => onChange({ ...value, correct: [event.target.value] })}>{bankLetters.map(letter => <option key={letter}>{letter}</option>)}</EqSelect></label>
  </div>
}

export function ChapterBank({ token, moduleId, chapterId, title, orientations }: {
  token: string; moduleId: string; chapterId: string; title: string; orientations: string[]
}) {
  const path = `teacher/modules/${moduleId}/chapters/${chapterId}/bank/`
  const [data, setData] = useState<Bank | null>(null)
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [notice, setNotice] = useState("")
  const [error, setError] = useState("")
  const [difficulty, setDifficulty] = useState<Difficulty>("medium")
  const [orientation, setOrientation] = useState(orientations[0] ?? "knowledge")
  const [filterDifficulty, setFilterDifficulty] = useState("")
  const [filterOrientation, setFilterOrientation] = useState("")
  const [description, setDescription] = useState("")
  const [count, setCount] = useState(1)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState<"list" | "add">("list")
  const [mode, setMode] = useState<"file" | "manual" | "convert">("file")
  const [draft, setDraft] = useState<BankInput>(blank)
  const [edit, setEdit] = useState<Question | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    chapterApi<Bank>(token, `${path}?page=${page}&difficulty=${filterDifficulty}&orientation=${filterOrientation}`, { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setData(result) })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [token, path, page, revision, filterDifficulty, filterOrientation])

  async function run(operation: () => Promise<void>) {
    if (busy) return
    setBusy(true); setError(""); setNotice("")
    try { await operation() } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  async function convert(source: File) {
    if (source.size > 4 * 1024 * 1024) throw Error("Le fichier dépasse 4 Mio.")
    const questions = convertBank(source.name, await source.text())
    const json = new File([JSON.stringify({ version: 1, questions }, null, 2)], "banque-convertie.json", { type: "application/json" })
    const url = URL.createObjectURL(json)
    const download = document.createElement("a")
    download.href = url; download.download = json.name; download.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    setFile(json); setCount(questions.length); setMode("file"); setNotice("JSON converti, prêt à importer.")
  }
  async function add() {
    const declaration = { expected_count: mode === "manual" ? 1 : count, difficulty, orientation, description }
    let body: unknown = { ...declaration, question: draft }
    if (mode === "file") {
      if (!file) return
      const form = new FormData()
      Object.entries(declaration).forEach(([key, value]) => form.append(key, String(value)))
      form.append("file", file)
      body = form
    }
    const result = await chapterApi<{ imported: number }>(token, path, { body })
    setFile(null); setDraft(blank()); setPage(1); setRevision(value => value + 1); setTab("list")
    setNotice(`${result.imported} question(s) ajoutée(s).`)
  }
  async function save() {
    if (!edit) return
    const { stem, choices, correct, explanations } = edit
    await chapterApi(token, path + edit.id + "/", { method: "PATCH", body: { stem, choices, correct, explanations } })
    setEdit(null); setRevision(value => value + 1); setNotice("Question enregistrée.")
  }
  return <section className="v8-card eq-bank" aria-label={`Banque de questions · ${title}`}>
    <header className="v8-header" style={{ alignItems: "flex-start", justifyContent: "space-between", flexWrap: "wrap", gap: "12px" }}>
      <div><h3>Banque de questions</h3><p>{title}</p></div>
      <div style={{ display: "inline-flex", flexDirection: "column", alignItems: "center", gap: "6px" }}>
        <button type="button" className="v8-secondary v8-auto" onClick={downloadJsonTemplate} style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
          Modèle JSON
        </button>
        <button
          type="button"
          onClick={() => {
            void navigator.clipboard.writeText(AI_JSON_PROMPT);
            setNotice("Prompt IA copié ! Collez-le dans Gemini ou ChatGPT avec votre cours.");
          }}
          style={{
            background: "transparent",
            border: "none",
            padding: 0,
            fontSize: "0.8rem",
            fontWeight: 500,
            color: "#2563eb",
            textDecoration: "underline",
            textUnderlineOffset: "3px",
            cursor: "pointer",
            textAlign: "center",
          }}
        >
          Copier le prompt IA
        </button>
      </div>
    </header>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <div className="eq-segmented-pills" role="tablist" aria-label="Actions de la banque">
      <button type="button" role="tab" className="eq-pill-btn" aria-selected={tab === "list"} onClick={() => setTab("list")}>Questions disponibles</button>
      <button type="button" role="tab" className="eq-pill-btn" aria-selected={tab === "add"} onClick={() => setTab("add")}>+ Ajouter des questions</button>
    </div>
    {tab === "add" ? <div className="eq-bank-add-panel">
      <form onSubmit={event => { event.preventDefault(); void run(add) }}>
        <fieldset disabled={busy}>
          <h4 className="eq-bank-step-title">1. Configuration pédagogique</h4>
          <div className="eq-bank-choice">
            <label className="v8-field">Difficulté<EqSelect value={difficulty} onChange={event => setDifficulty(event.target.value as Difficulty)}>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</EqSelect></label>
            <label className="v8-field">Orientation pédagogique<EqSelect value={orientation} onChange={event => setOrientation(event.target.value)}>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</EqSelect></label>
          </div>
          <label className="v8-field">Concept / Description pédagogique<textarea required maxLength={4000} rows={2} placeholder="Ex. Classes, objets, héritage et encapsulation" value={description} onChange={event => setDescription(event.target.value)} /></label>
          {mode !== "manual" && <label className="v8-field">Nombre de questions<input type="number" min={1} max={500} required value={count} onChange={event => setCount(Number(event.target.value))} /></label>}

          <h4 className="eq-bank-step-title">2. Source des questions</h4>
          <div className="eq-compact-actions" style={{ marginBottom: "12px" }}>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "file"} onClick={() => { setMode("file"); setFile(null) }}>Importer un fichier JSON</button>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "convert"} onClick={() => { setMode("convert"); setFile(null) }}>Convertir XHTML / HTML / XML en JSON</button>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "manual"} onClick={() => setMode("manual")}>Saisie manuelle</button>
          </div>

          {mode === "convert" ? <div className="eq-convert-box">
            <p className="eq-muted">Vous n’avez pas encore de fichier JSON ? Sélectionnez un fichier XHTML, HTML structuré E-QUIZ ou XML Moodle pour le convertir automatiquement en JSON prêt à importer.</p>
            <label className="v8-field">Fichier XHTML, HTML ou XML<input type="file" accept=".xml,.html,.htm,.xhtml" disabled={busy}
              onChange={event => { const source = event.target.files?.[0]; if (source) void run(() => convert(source)) }} /></label>
          </div> : mode === "manual" ? <QuestionFields manual value={draft} onChange={setDraft} /> : <>
            <label className="v8-field">Fichier JSON<input type="file" accept=".json,application/json" key={revision} onChange={event => {
              const selected = event.target.files?.[0] ?? null
              if (selected && !/\.json$/i.test(selected.name)) {
                setMode("convert"); setFile(null)
                if (/\.(xml|x?html?)$/i.test(selected.name)) void run(() => convert(selected))
                else setError("Convertissez ce fichier au format JSON.")
              } else setFile(selected)
            }} /></label>
            {file && <p className="eq-muted">Fichier prêt : <strong>{file.name}</strong></p>}
          </>}
          {mode !== "convert" && <button type="submit" className="v8-primary v8-auto" style={{ marginTop: "12px" }} disabled={mode === "file" && !file}>{busy ? "Enregistrement…" : "Enregistrer dans la banque"}</button>}
        </fieldset>
      </form>
    </div> : <>
      {data?.batches?.length ? <details><summary>Imports et déclarations pédagogiques</summary><ul>{data.batches.map(batch => <li key={batch.id}><strong>{difficulties[batch.difficulty]} · {label(batch.orientation)} · {batch.available}/{batch.expected_count}</strong><p>{batch.description}</p></li>)}</ul></details> : null}
      <div className="eq-bank-choice">
        <label className="v8-field">Filtrer par difficulté<EqSelect value={filterDifficulty} onChange={event => { setPage(1); setFilterDifficulty(event.target.value) }}><option value="">Toutes les difficultés</option>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</EqSelect></label>
        <label className="v8-field">Filtrer par orientation<EqSelect value={filterOrientation} onChange={event => { setPage(1); setFilterOrientation(event.target.value) }}><option value="">Toutes les orientations</option>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</EqSelect></label>
      </div>
      {!data ? !error && <WorkspaceLoading label="Chargement de la banque…" compact /> : !data.results.length ? <div className="eq-bank-empty"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><p>Aucune question pour cette sélection.</p><span>Modifiez vos filtres ou ajoutez de nouvelles questions à ce chapitre.</span></div> :
        <ul className="eq-bank-questions">{data.results.map(question => <li key={question.id}>
          <p><strong>{question.stem}</strong></p><small>{question.external_id} · {difficulties[question.difficulty]} · {label(question.orientation)}</small>
          <details><summary>Propositions et réponses</summary><ol type="A">{question.choices.map((choice, index) => <li key={choice}>{choice} {question.correct.includes(bankLetters[index]) ? "✓" : ""}{question.explanations[index] !== "-" && <small> · {question.explanations[index]}</small>}</li>)}</ol></details>
          <div className="eq-compact-actions"><button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => setEdit(question)}>Modifier</button>
            <button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => {
              if (window.confirm("Retirer cette question de la banque ?")) void run(async () => {
                await chapterApi(token, path + question.id + "/", { method: "DELETE" })
                setEdit(null); setPage(1); setRevision(value => value + 1); setNotice("Question retirée.")
              })
            }}>Retirer</button></div>
          {edit?.id === question.id && <form onSubmit={event => { event.preventDefault(); void run(save) }}><fieldset disabled={busy}>
            <QuestionFields value={edit} onChange={value => setEdit({ ...edit, ...value })} />
            <div className="eq-compact-actions"><button className="v8-primary v8-auto">Enregistrer</button><button type="button" className="v8-secondary v8-auto" onClick={() => setEdit(null)}>Annuler</button></div>
          </fieldset></form>}
        </li>)}</ul>}
      {data && (page > 1 || data.has_next) && <div className="eq-compact-actions">
        <button type="button" className="v8-secondary v8-auto" disabled={page === 1} onClick={() => setPage(value => value - 1)}>Précédent</button>
        <button type="button" className="v8-secondary v8-auto" disabled={!data.has_next} onClick={() => setPage(value => value + 1)}>Suivant</button>
      </div>}
    </>}
  </section>
}
