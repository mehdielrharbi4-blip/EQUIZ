import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { AdminPromotions } from "./AdminPromotions"
import { LanguageProvider } from "./LanguageProvider"

const promo = { id: "12345678-1234-4234-8234-123456789abc", annee: 2026, cursus: "EMINES", niveau: "1A", annee_diplomation: 2029, archivee: false }
const fetchMock = jest.fn()
function response(body: unknown, status = 200) {
  return Promise.resolve({ ok: status >= 200 && status < 300, status, json: async () => body })
}
beforeEach(() => { localStorage.clear(); fetchMock.mockReset(); global.fetch = fetchMock })
function show() { return render(<LanguageProvider><AdminPromotions token="test-token" /></LanguageProvider>) }

test("creates a real promotion and refreshes the directory", async () => {
  fetchMock.mockImplementation((_url: string, init: RequestInit) => init.method === "POST" ? response(promo, 201) : response({ results: [], page: 1, has_next: false }))
  show()
  await screen.findByText("Aucune promotion enregistrée.")
  fireEvent.change(screen.getByLabelText("Année universitaire (début)"), { target: { value: "2026" } })
  fireEvent.change(screen.getByLabelText("Année de diplomation"), { target: { value: "2029" } })
  fireEvent.change(screen.getByLabelText("Cursus"), { target: { value: "EMINES" } })
  fireEvent.change(screen.getByLabelText("Niveau"), { target: { value: "1A" } })
  fireEvent.click(screen.getByRole("button", { name: "Créer une promotion" }))
  await screen.findByText("Opération enregistrée.")
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/admin/promotions/"), expect.objectContaining({ method: "POST", body: JSON.stringify({ action: "create", annee: 2026, cursus: "EMINES", niveau: "1A", annee_diplomation: 2029 }) }))
})

test("loads real members and requests assignment of an existing teacher", async () => {
  fetchMock.mockImplementation((url: string, init: RequestInit) => init.method === "POST" ? response({ ok: true }) : response({ results: url.includes("promotion=") ? [] : [promo], page: 1, has_next: false }))
  show()
  fireEvent.click(await screen.findByRole("button", { name: "Afficher les affectations" }))
  await screen.findByText("Aucune affectation.")
  fireEvent.change(screen.getByLabelText("Email du compte existant"), { target: { value: "teacher@example.com" } })
  fireEvent.change(screen.getByLabelText("Rôle"), { target: { value: "TEACHER" } })
  fireEvent.click(screen.getByRole("button", { name: "Affecter" }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/admin/promotions/"), expect.objectContaining({ method: "POST", body: JSON.stringify({ action: "assign", promotion: promo.id, email: "teacher@example.com", role: "TEACHER" }) })))
})
