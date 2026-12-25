import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { LanguageProvider } from "./LanguageProvider"
import { ChapterQuestions } from "./ChapterQuestions"
import { getIndex } from "./rag-api"

jest.mock("./rag-api", () => ({
  getIndex: jest.fn(),
  reindex: jest.fn(),
}))

jest.mock("./useGenerationJob", () => ({
  useGenerationJob: () => ({
    job: null,
    busy: false,
    error: null,
    start: jest.fn(),
    cancel: jest.fn(),
    reset: jest.fn(),
  }),
}))

jest.mock("./GenerationDraftCard", () => ({
  GenerationDraftCard: () => <article>Question générée</article>,
  GenerationEmptyState: () => <p>Aucune question en attente de relecture</p>,
  GenerationErrorState: () => <p>Erreur de génération</p>,
  GenerationProgressState: () => <p>Génération en cours</p>,
}))

const getIndexMock = jest.mocked(getIndex)

test("affiche l’état de l’index et le formulaire RAG du chapitre", async () => {
  getIndexMock.mockResolvedValue({
    documents: [{
      id: "document-1",
      nom: "Java POO.pdf",
      extraction: "READY",
      chunks: 42,
      embed_model: "qwen3-embedding:0.6b",
    }],
  })

  render(<LanguageProvider><ChapterQuestions
    token="token"
    moduleId="module-1"
    chapterId="chapter-1"
    title="Classes et objets"
    orientations={["knowledge"]}
  /></LanguageProvider>)

  expect((await screen.findAllByText("Java POO.pdf")).length).toBe(2)
  expect(screen.getAllByText("READY").length).toBe(2)
  expect(screen.getByRole("heading", { name: "Questions du chapitre" })).toBeInTheDocument()
  expect(screen.getByRole("combobox", { name: "Orientation pédagogique" })).toHaveTextContent("Connaissances et concepts")
  expect(screen.getByRole("button", { name: "Générer les questions" })).toBeEnabled()

  fireEvent.change(screen.getByRole("spinbutton", { name: "Nombre de questions" }), { target: { value: "3" } })
  await waitFor(() => expect(screen.getByRole("spinbutton", { name: "Nombre de questions" })).toHaveValue(3))
})
