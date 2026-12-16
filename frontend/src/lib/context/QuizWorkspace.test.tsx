import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QuizWorkspace } from "./QuizWorkspace"
import { displayChoices } from "./QuizAttempts"
import { LanguageProvider } from "./LanguageProvider"

const fetchMock = jest.fn()
const moduleId = "math"
const chapterId = "integrales"
const ticket = { id: "attempt", questions: [{ stem: "Question du serveur" }] }

function response(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: async () => body })
}

function prepare(startStatus = 201) {
  fetchMock.mockImplementation((url: string) => {
    if (url.includes("/quiz/start/")) return response(
      startStatus === 201 ? ticket : { message: "10 questions demandées, 1 disponible." }, startStatus)
    if (url.includes("/quiz/options/")) return response({
      module: moduleId, orientations: ["knowledge"],
      chapters: [{ id: chapterId, titre: "Intégration", count: 12 }, { id: "empty", titre: "Suites", count: 0 }],
    })
    return response({ page: 1, has_next: false, results: [{ id: moduleId, titre: "Mathématiques", icone: "📐" }] })
  })
}

beforeEach(() => { fetchMock.mockReset(); global.fetch = fetchMock })

test("starts a practice attempt using chapters and difficulty", async () => {
  prepare()
  const onStart = jest.fn()
  render(<LanguageProvider><QuizWorkspace token="test-token" onStart={onStart} /></LanguageProvider>)
  fireEvent.click(await screen.findByRole("button", { name: /Mathématiques/ }))
  fireEvent.click(await screen.findByRole("checkbox", { name: /Intégration/ }))
  expect(screen.getByRole("checkbox", { name: /Suites/ })).toBeDisabled()
  fireEvent.change(screen.getByLabelText("Difficulté"), { target: { value: "hard" } })
  fireEvent.click(screen.getByRole("button", { name: /Démarrer/ }))
  await waitFor(() => expect(onStart).toHaveBeenCalledWith(ticket))
  const [, request] = fetchMock.mock.calls.find(([url]) => url.endsWith("/quiz/start/"))!
  expect(JSON.parse(request.body)).toEqual({ module: moduleId, chapters: [chapterId], orientations: [], count: 10, difficulty: "hard" })
})

test("keeps the chapter selected on an insufficient stock response", async () => {
  prepare(409)
  const onStart = jest.fn()
  render(<LanguageProvider><QuizWorkspace token="test-token" onStart={onStart} /></LanguageProvider>)
  fireEvent.click(await screen.findByRole("button", { name: /Mathématiques/ }))
  const chapter = await screen.findByRole("checkbox", { name: /Intégration/ })
  fireEvent.click(chapter)
  fireEvent.click(screen.getByRole("button", { name: /Démarrer/ }))
  expect(await screen.findByRole("alert")).toHaveTextContent("10 questions demandées, 1 disponible.")
  expect(chapter).toBeChecked()
  expect(onStart).not.toHaveBeenCalled()
})

test("removes complete option prefixes without changing the stored order", () => {
  expect(displayChoices(["D : Quatre", "B : Deux", "A : Un", "C : Trois"])).toEqual(["Quatre", "Deux", "Un", "Trois"])
  expect(displayChoices(["A vector", "B field", "C constant"])).toEqual(["A vector", "B field", "C constant"])
})
