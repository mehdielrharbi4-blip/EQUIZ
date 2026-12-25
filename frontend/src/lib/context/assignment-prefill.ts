import type { Draft } from "./rag-api"

/** Hands accepted AI drafts from the chapter screen to the assignment form, which is not mounted yet. */
export type AssignmentPrefill = { moduleId: string; chapterId: string; questions: Draft[] }

const KEY = "equiz_assignment_prefill_v1"

export function savePrefill(prefill: AssignmentPrefill): void {
  window.sessionStorage.setItem(KEY, JSON.stringify(prefill))
}

export function readPrefill(): AssignmentPrefill | null {
  try {
    const value = JSON.parse(window.sessionStorage.getItem(KEY) ?? "null")
    return value && typeof value.moduleId === "string" && typeof value.chapterId === "string" && Array.isArray(value.questions) ? value : null
  } catch {
    return null
  }
}

export function clearPrefill(): void {
  try { window.sessionStorage.removeItem(KEY) } catch {}
}
