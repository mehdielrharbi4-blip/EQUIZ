import { chapterApi } from "./chapter-api"

export type Difficulty = "easy" | "medium" | "hard"
export type DraftCorrect = "A" | "B" | "C" | "D"
export type DraftFlag = "LOW_SUPPORT" | "NEAR_DUPLICATE"

export type DraftSource = {
  document_id: string
  document_name: string
  chapter_title: string
  chunk_id: string
  pages: number[]
  excerpt: string
  support_sentence: string
  support_score: number
}

export type Draft = {
  draft_id: string
  stem: string
  choices: [string, string, string, string]
  correct: DraftCorrect
  explanations: [string, string, string, string]
  difficulty: Difficulty
  orientation: string
  source: DraftSource
  flags: DraftFlag[]
}

export type JobStatus = "QUEUED" | "RUNNING" | "DONE" | "FAILED" | "CANCELLED"

export type Job = {
  id: string
  status: JobStatus
  model: string
  progress: { requested: number; done: number; failed: number }
  drafts: Draft[]
  warnings: string[]
  error: string | null
}

export type IndexDocument = {
  id: string
  nom: string
  extraction: "PENDING" | "READY" | "NO_TEXT" | "FAILED"
  chunks: number
  embed_model: string
}

export type IndexResponse = { documents: IndexDocument[] }

export type GenerateBody = {
  count: number
  difficulty: Difficulty
  orientation: string
  document_ids?: string[]
  language?: "fr" | "en" | "ar"
  instructions?: string
  seed?: number
}

export type GenerateRequest = GenerateBody & {
  module_id: string
  chapter_id: string
}

export type StartGenerationResponse = {
  job_id: string
  status: "QUEUED" | "RUNNING"
  queue_position: number
}

export type RagHealth = {
  ollama: boolean
  llm_model: string
  embed_model: string
  models_present: boolean
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}

function isString(value: unknown): value is string {
  return typeof value === "string"
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(isString)
}

function isNonNegativeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0
}

function isFourStrings(value: unknown): value is [string, string, string, string] {
  return Array.isArray(value) && value.length === 4 && value.every(isString)
}

function isDifficulty(value: unknown): value is Difficulty {
  return value === "easy" || value === "medium" || value === "hard"
}

function isCorrect(value: unknown): value is DraftCorrect {
  return value === "A" || value === "B" || value === "C" || value === "D"
}

function isDraftFlag(value: unknown): value is DraftFlag {
  return value === "LOW_SUPPORT" || value === "NEAR_DUPLICATE"
}

function isDraftSource(value: unknown): value is DraftSource {
  return isRecord(value)
    && isString(value.document_id)
    && isString(value.document_name)
    && isString(value.chapter_title)
    && isString(value.chunk_id)
    && Array.isArray(value.pages)
    && value.pages.every(page => Number.isInteger(page) && page > 0)
    && isString(value.excerpt)
    && isString(value.support_sentence)
    && typeof value.support_score === "number"
    && Number.isFinite(value.support_score)
}

export function isDraft(value: unknown): value is Draft {
  return isRecord(value)
    && isString(value.draft_id)
    && isString(value.stem)
    && isFourStrings(value.choices)
    && isCorrect(value.correct)
    && isFourStrings(value.explanations)
    && isDifficulty(value.difficulty)
    && isString(value.orientation)
    && isDraftSource(value.source)
    && Array.isArray(value.flags)
    && value.flags.every(isDraftFlag)
}

function isJobStatus(value: unknown): value is JobStatus {
  return value === "QUEUED"
    || value === "RUNNING"
    || value === "DONE"
    || value === "FAILED"
    || value === "CANCELLED"
}

export function isJob(value: unknown): value is Job {
  if (!isRecord(value) || !isString(value.id) || !isJobStatus(value.status) || !isString(value.model)) return false
  const progress = value.progress
  return isRecord(progress)
    && isNonNegativeInteger(progress.requested)
    && isNonNegativeInteger(progress.done)
    && isNonNegativeInteger(progress.failed)
    && Array.isArray(value.drafts)
    && value.drafts.every(isDraft)
    && isStringArray(value.warnings)
    && (value.error === null || isString(value.error))
}

function isIndexDocument(value: unknown): value is IndexDocument {
  return isRecord(value)
    && isString(value.id)
    && isString(value.nom)
    && (value.extraction === "PENDING" || value.extraction === "READY" || value.extraction === "NO_TEXT" || value.extraction === "FAILED")
    && isNonNegativeInteger(value.chunks)
    && isString(value.embed_model)
}

function isIndexResponse(value: unknown): value is IndexResponse {
  return isRecord(value) && Array.isArray(value.documents) && value.documents.every(isIndexDocument)
}

function isStartGenerationResponse(value: unknown): value is StartGenerationResponse {
  return isRecord(value)
    && isString(value.job_id)
    && (value.status === "QUEUED" || value.status === "RUNNING")
    && Number.isInteger(value.queue_position)
}

function isRagHealth(value: unknown): value is RagHealth {
  return isRecord(value)
    && typeof value.ollama === "boolean"
    && isString(value.llm_model)
    && isString(value.embed_model)
    && typeof value.models_present === "boolean"
}

function checked<T>(value: unknown, guard: (candidate: unknown) => candidate is T, label: string): T {
  if (!guard(value)) throw Error(`Réponse serveur invalide (${label}).`)
  return value
}

export function startGeneration(
  token: string,
  moduleId: string,
  chapterId: string,
  body: GenerateBody,
  signal?: AbortSignal,
): Promise<StartGenerationResponse> {
  return chapterApi<unknown>(token, `teacher/modules/${moduleId}/chapters/${chapterId}/generate/`, {
    method: "POST",
    body,
    signal,
  }).then(value => checked(value, isStartGenerationResponse, "démarrage de génération"))
}

export function getJob(token: string, jobId: string, signal?: AbortSignal): Promise<Job> {
  return chapterApi<unknown>(token, `teacher/generation-jobs/${jobId}/`, { signal })
    .then(value => checked(value, isJob, "job de génération"))
}

export function cancelJob(token: string, jobId: string, signal?: AbortSignal): Promise<void> {
  return chapterApi<unknown>(token, `teacher/generation-jobs/${jobId}/cancel/`, {
    method: "POST",
    body: {},
    signal,
  }).then(() => undefined)
}

export function getIndex(token: string, moduleId: string, chapterId: string, signal?: AbortSignal): Promise<IndexResponse> {
  return chapterApi<unknown>(token, `teacher/modules/${moduleId}/chapters/${chapterId}/index/`, { signal })
    .then(value => checked(value, isIndexResponse, "index du chapitre"))
}

export function reindex(
  token: string,
  moduleId: string,
  chapterId: string,
  documentId?: string,
  signal?: AbortSignal,
): Promise<void> {
  return chapterApi<unknown>(token, `teacher/modules/${moduleId}/chapters/${chapterId}/index/reindex/`, {
    method: "POST",
    body: documentId ? { document_id: documentId } : {},
    signal,
  }).then(() => undefined)
}

export function getRagHealth(token: string, signal?: AbortSignal): Promise<RagHealth> {
  return chapterApi<unknown>(token, "teacher/rag/health/", { signal })
    .then(value => checked(value, isRagHealth, "état du service RAG"))
}
