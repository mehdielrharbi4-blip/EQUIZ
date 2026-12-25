import { isDraft, isJob } from "./rag-api"

const source = {
  document_id: "document-1",
  document_name: "Cours.pdf",
  chapter_title: "Chapitre 1",
  chunk_id: "chunk-1",
  pages: [1, 2],
  excerpt: "Un extrait de cours.",
  support_sentence: "Un extrait de cours.",
  support_score: 0.82,
}

const draft = {
  draft_id: "draft-1",
  stem: "Quelle est la bonne réponse ?",
  choices: ["Une", "Deux", "Trois", "Quatre"],
  correct: "B",
  explanations: ["Non", "Oui", "Non", "Non"],
  difficulty: "medium",
  orientation: "knowledge",
  source,
  flags: [],
} as const

test("isDraft accepte un brouillon conforme et rejette une source incomplète", () => {
  expect(isDraft(draft)).toBe(true)
  expect(isDraft({ ...draft, source: { ...source, pages: [0] } })).toBe(false)
})

test("isJob vérifie le statut, la progression et les brouillons", () => {
  const job = {
    id: "job-1",
    status: "DONE",
    model: "qwen3.5:4b",
    progress: { requested: 1, done: 1, failed: 0 },
    drafts: [draft],
    warnings: [],
    error: null,
  }
  expect(isJob(job)).toBe(true)
  expect(isJob({ ...job, status: "UNKNOWN" })).toBe(false)
  expect(isJob({ ...job, progress: { requested: 1, done: -1, failed: 0 } })).toBe(false)
})
