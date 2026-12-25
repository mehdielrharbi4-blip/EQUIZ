import { act, fireEvent, render, screen } from "@testing-library/react"
import { StudentQuiz } from "./StudentQuiz"
import { LanguageProvider } from "./LanguageProvider"

const response = (data: unknown, status = 200) => Promise.resolve({ ok: status < 400, status, json: async () => data } as Response)
const fetchMock = jest.fn()

beforeEach(() => {
  jest.useFakeTimers()
  global.fetch = fetchMock as unknown as typeof fetch
  fetchMock.mockReset()
  fetchMock.mockImplementation((url: string, init: RequestInit) => {
    if (url.includes("student/modules/")) return response({ results: [{ id: "m1", titre: "Informatique", icone: "💻" }], has_next: false, page: 1 })
    if (url.includes("options/")) return response({ orientations: ["knowledge"], chapters: [{ id: "c1", titre: "Boucles", ready: true }, { id: "c2", titre: "Vide", ready: false }] })
    if (url.endsWith("quiz/generate/")) return init.method === "POST" ? response({ job_id: "j1" }, 202) : response({ job: null })
    if (url.endsWith("jobs/j1/")) return response({ id: "j1", status: "DONE", error: null, progress: { requested: 1, done: 1, failed: 0 } })
    if (url.endsWith("jobs/j1/attempt/")) return response({ id: "a1", lease: "x", heartbeat_seconds: 20, response_format: "single", questions: [{ stem: "Que fait une boucle ?", choices: ["a", "b", "c", "d"], difficulty: "medium" }] }, 201)
    return response({})
  })
})
afterEach(() => jest.useRealTimers())

const flush = () => act(async () => { await jest.advanceTimersByTimeAsync(2500) })

test("the student configures a quiz and receives the generated questions", async () => {
  render(<LanguageProvider initialLocale="fr"><StudentQuiz token="t" /></LanguageProvider>)
  await flush()
  fireEvent.click(screen.getByRole("button", { name: /Informatique/ }))
  await flush()
  expect(screen.getByRole("checkbox", { name: /Vide/ })).toBeDisabled()
  fireEvent.click(screen.getByRole("checkbox", { name: /Boucles/ }))
  fireEvent.click(screen.getByRole("button", { name: "Générer mon quiz" }))
  await flush()
  await flush()
  expect(screen.getByText("Que fait une boucle ?")).toBeInTheDocument()
  const sent = fetchMock.mock.calls.find(([url, init]) => url.endsWith("quiz/generate/") && init.method === "POST")!
  expect(JSON.parse(sent[1].body)).toEqual({ module: "m1", chapters: ["c1"], orientations: [], difficulty: "medium", count: 10, language: "fr" })
})
