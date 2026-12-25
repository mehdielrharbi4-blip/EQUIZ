import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { AssignmentsPanel } from "./AssignmentsPanel"
import { readPrefill, savePrefill } from "./assignment-prefill"
import type { Draft } from "./rag-api"

const draft: Draft = {
  draft_id: "d1", stem: "Combien font 2 + 2 ?", choices: ["3", "4", "5", "6"], correct: "B",
  explanations: ["Non", "Oui", "Non", "Non"], difficulty: "easy", orientation: "knowledge", flags: [],
  source: { document_id: "doc", document_name: "cours.pdf", chapter_title: "Chap1", chunk_id: "c", pages: [2], excerpt: "4", support_sentence: "4", support_score: 1 },
}

test("accepted drafts reach the assignment form and are posted as the ai source", async () => {
  const posted: Record<string, unknown>[] = []
  const reply = (body: unknown) => Promise.resolve({ ok: true, status: 200, json: async () => body })
  const item = { id: "a1", title: "Devoir IA", module: "Info", due_at: "2030-01-01T00:00:00Z", published: false, publishable: true, count: 1, format: "single", questions: [] }
  global.fetch = jest.fn((url: string, init: RequestInit) => {
    if (init.method === "POST") { posted.push(JSON.parse(init.body as string)); return reply(item) }
    if (url.includes("/chapters/")) return reply({ results: [{ id: "c1", titre: "Chap1" }], has_next: false, page: 1 })
    if (url.includes("teacher/modules/")) return reply({ results: [{ id: "m1", titre: "Info", orientations: ["knowledge"] }], has_next: false, page: 1 })
    return reply(url.endsWith("a1/") ? item : [])
  }) as unknown as typeof fetch
  window.sessionStorage.clear()
  savePrefill({ moduleId: "m1", chapterId: "c1", questions: [draft] })
  render(<AssignmentsPanel role="TEACHER" token="t" />)
  expect(await screen.findByDisplayValue("Combien font 2 + 2 ?")).toBeInTheDocument()
  expect(readPrefill()).toBeNull()
  fireEvent.change(screen.getByLabelText("Titre"), { target: { value: "Devoir IA" } })
  fireEvent.change(screen.getByLabelText("Échéance"), { target: { value: "2030-01-01T10:00" } })
  const submit = screen.getByRole("button", { name: "Préparer le devoir" })
  await waitFor(() => expect(submit).toBeEnabled())
  fireEvent.click(submit)
  await waitFor(() => expect(posted).toHaveLength(1))
  expect(posted[0].config).toMatchObject({ source: "ai", count: 1, chapters: ["c1"], questions: [{ correct: ["B"], source: { document_id: "doc" } }] })
})
