import { render, screen, fireEvent, waitFor } from "@testing-library/react"
import { LogoutForm } from "./LogoutForm"
import { LanguageProvider } from "./LanguageProvider"

const mockSignOut = jest.fn()
const mockReplace = jest.fn()
jest.mock("./AuthProvider", () => ({ useAuth: () => ({ signOut: mockSignOut }) }))
jest.mock("./session-navigation", () => ({ replaceSessionPage: (path: string) => mockReplace(path) }))

beforeEach(() => { jest.clearAllMocks() })
function show() { render(<LanguageProvider initialLocale="fr"><LogoutForm /></LanguageProvider>) }
it("replaces the page only after the browser session is revoked", async () => {
  mockSignOut.mockResolvedValueOnce(true)
  show(); fireEvent.click(screen.getByRole("button", { name: "Déconnexion" }))
  await waitFor(() => expect(mockReplace).toHaveBeenCalledWith("/login"))
  expect(mockSignOut).toHaveBeenCalledTimes(1)
})
it("does not claim a failed logout succeeded", async () => {
  mockSignOut.mockResolvedValueOnce(false)
  show(); fireEvent.click(screen.getByRole("button", { name: "Déconnexion" }))
  await waitFor(() => expect(mockSignOut).toHaveBeenCalledTimes(1))
  expect(mockReplace).not.toHaveBeenCalled()
})

it("icon-only logout keeps an accessible name without visible text", async () => {
  mockSignOut.mockResolvedValueOnce(true)
  render(<LanguageProvider initialLocale="fr"><LogoutForm iconOnly /></LanguageProvider>)
  const button=screen.getByRole("button", { name: "Déconnexion" })
  expect(button).toHaveTextContent(/^$/)
  fireEvent.click(button)
  await waitFor(()=>expect(mockReplace).toHaveBeenCalledWith("/login"))
})
