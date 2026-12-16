import { render, screen, fireEvent, waitFor, within } from "@testing-library/react"
import { AdminUsers } from "./AdminUsers"
import { LanguageProvider } from "./LanguageProvider"

const entry = { id: "test-id", nom: "Example", prenom: "Test", email: "test@example.com", role: "ADMIN", statut: "ACTIF", date_creation: "2026-01-01", identity_linked: true }
const mockFetch = jest.fn()
function show() {
  return render(<LanguageProvider initialLocale="fr"><AdminUsers token="test-token" /></LanguageProvider>)
}
function directory(enabled = false) {
  return { ok: true, status: 200, json: async () => ({ results: [entry], page: 1, has_next: false, creation_enabled: enabled }) }
}
beforeEach(() => {
  localStorage.clear()
  mockFetch.mockReset()
  global.fetch = mockFetch
  mockFetch.mockResolvedValue(directory())
})
it("renders actual directory and disables creation when backend is not ready", async () => {
  show()
  expect(await screen.findByText("Test Example")).toBeInTheDocument()
  expect(screen.getByRole("button", { name: "Créer le compte" })).toBeDisabled()
  expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining("/api/admin/users/?page=1"), expect.objectContaining({ headers: { Authorization: "Bearer test-token" }, cache: "no-store" }))
})
it("sends search filters", async () => {
  show()
  await screen.findByText("Test Example")
  fireEvent.change(screen.getByLabelText("Nom, prénom ou email"), { target: { value: "Example" } })
  fireEvent.click(screen.getByRole("button", { name: "Rechercher" }))
  await waitFor(() => expect(mockFetch).toHaveBeenLastCalledWith(expect.stringContaining("q=Example"), expect.anything()))
})
it("fails closed on a malformed directory", async () => {
  mockFetch.mockResolvedValue({ ok: true, json: async () => ({ results: [{ ...entry, role: "OTHER" }], page: 1, has_next: false, creation_enabled: true }) })
  show()
  expect(await screen.findByRole("alert")).toHaveTextContent("Impossible de charger les utilisateurs")
  expect(screen.getByRole("button", { name: "Créer le compte" })).toBeDisabled()
})
it("submits the profile and password and displays active account", async () => {
  mockFetch.mockResolvedValue(directory(true))
  mockFetch.mockImplementation(async (_url: string, options: RequestInit) => options.method === "POST" ? {
    ok: true, status: 201, json: async () => ({ ...entry, role: "TEACHER", statut: "ACTIF" }),
  } : directory(true))
  show()
  await screen.findByText("Test Example")
  const button = screen.getByRole("button", { name: "Créer le compte" })
  const form = within(button.closest("form")!)
  fireEvent.change(form.getByLabelText("Nom", { exact: true }), { target: { value: "New" } })
  fireEvent.change(form.getByLabelText("Prénom"), { target: { value: "Person" } })
  fireEvent.change(form.getByLabelText("Email institutionnel"), { target: { value: "new@example.com" } })
  fireEvent.change(form.getByLabelText("Mot de passe", { exact: true }), { target: { value: "Example-password-123" } })
  fireEvent.change(form.getByLabelText("Confirmer le mot de passe"), { target: { value: "Example-password-123" } })
  fireEvent.click(button)
  expect(await screen.findByText("Compte créé. Connexion immédiatement disponible.")).toBeInTheDocument()
  expect(mockFetch).toHaveBeenCalledWith(expect.stringMatching(/\/api\/admin\/users\/$/), expect.objectContaining({ method: "POST", body: JSON.stringify({ nom: "New", prenom: "Person", email: "new@example.com", role: "TEACHER", password: "Example-password-123" }) }))
})

it("rejects mismatched passwords without sending a request", async () => {
  mockFetch.mockResolvedValue(directory(true))
  show()
  await screen.findByText("Test Example")
  const button = screen.getByRole("button", { name: "Créer le compte" })
  const form = within(button.closest("form")!)
  fireEvent.change(form.getByLabelText("Nom", { exact: true }), { target: { value: "New" } })
  fireEvent.change(form.getByLabelText("Prénom"), { target: { value: "Person" } })
  fireEvent.change(form.getByLabelText("Email institutionnel"), { target: { value: "new@example.com" } })
  fireEvent.change(form.getByLabelText("Mot de passe", { exact: true }), { target: { value: "Example-password-123" } })
  fireEvent.change(form.getByLabelText("Confirmer le mot de passe"), { target: { value: "Different-password-123" } })
  fireEvent.click(button)
  expect(await screen.findByRole("alert")).toHaveTextContent("Les mots de passe doivent correspondre")
  expect(mockFetch).toHaveBeenCalledTimes(1)
})


it("protects administrator and sends explicit disable only after confirmation", async () => {
  const teacher = { ...entry, id: "teacher-id", role: "TEACHER", prenom: "Teacher" }
  const list = { ok: true, status: 200, json: async () => ({ results: [entry, teacher], page: 1, has_next: false, creation_enabled: true }) }
  mockFetch.mockResolvedValueOnce(list).mockResolvedValueOnce({ status: 200, json: async () => ({ ...teacher, statut: "DESACTIVE" }) }).mockResolvedValue(list)
  show()
  await screen.findByText("Teacher Example")
  expect(screen.getAllByRole("button", { name: "Désactiver" })).toHaveLength(1)
  fireEvent.click(screen.getByRole("button", { name: "Désactiver" }))
  expect(mockFetch).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByRole("button", { name: "Confirmer" }))
  expect(await screen.findByText("Compte mis à jour.")).toBeInTheDocument()
  expect(mockFetch).toHaveBeenCalledWith(expect.stringMatching(/teacher-id\/$/), expect.objectContaining({ method: "POST", body: JSON.stringify({ action: "disable" }) }))
})


it("changes a linked teacher password only through the administrative action", async () => {
  const teacher = { ...entry, id: "teacher-id", role: "TEACHER", prenom: "Teacher" }
  const list = { ok: true, status: 200, json: async () => ({ results: [entry, teacher], page: 1, has_next: false, creation_enabled: true }) }
  mockFetch.mockResolvedValueOnce(list).mockResolvedValueOnce({ status: 200, json: async () => teacher }).mockResolvedValue(list)
  show()
  await screen.findByText("Teacher Example")
  const button = screen.getByRole("button", { name: "Modifier le mot de passe" })
  fireEvent.click(button)
  expect(mockFetch).toHaveBeenCalledTimes(1)
  const submit = screen.getByRole("button", { name: "Confirmer" })
  const form = within(submit.closest("form")!)
  fireEvent.change(form.getByLabelText("Mot de passe", { exact: true }), { target: { value: "New-example-password-123" } })
  fireEvent.change(form.getByLabelText("Confirmer le mot de passe"), { target: { value: "New-example-password-123" } })
  fireEvent.click(submit)
  expect(await screen.findByText("Compte mis à jour.")).toBeInTheDocument()
  expect(mockFetch).toHaveBeenCalledWith(expect.stringMatching(/teacher-id\/$/), expect.objectContaining({ method: "POST", body: JSON.stringify({ action: "password", password: "New-example-password-123" }) }))
})


it("confirms account deletion and hides the archived account", async () => {
  const teacher = { ...entry, id: "teacher-id", role: "TEACHER" }
  const result = (row: typeof teacher) => ({ ok: true, status: 200, json: async () => ({ results: [row], page: 1, has_next: false, creation_enabled: true }) })
  const deleted = { ...teacher, statut: "DESACTIVE", identity_linked: false }
  mockFetch.mockResolvedValueOnce(result(teacher))
  mockFetch.mockResolvedValueOnce({ ok: true, status: 200, json: async () => deleted })
  mockFetch.mockResolvedValue(result(deleted))
  show()
  fireEvent.click(await screen.findByRole("button", { name: "Supprimer le compte" }))
  expect(mockFetch).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByRole("button", { name: "Confirmer" }))
  await screen.findByText("Compte supprimé. Historique conservé.")
  expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining("/teacher-id/"), expect.objectContaining({ method: "POST", body: JSON.stringify({ action: "delete" }) }))
  await waitFor(() => expect(screen.queryByRole("cell", { name: teacher.email })).not.toBeInTheDocument())
  expect(screen.queryByText("Supprimé", { exact: false, selector: "td" })).not.toBeInTheDocument()
  expect(screen.queryByRole("button", { name: "Réactiver" })).not.toBeInTheDocument()
})
