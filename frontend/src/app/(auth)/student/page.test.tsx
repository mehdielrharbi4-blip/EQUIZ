import { render, screen, fireEvent } from "@testing-library/react"
import Dashboard from "./dashboard"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import type { Locale } from "@/lib/i18n/translations"
import type { UserMeResponse } from "@/lib/api/auth-contract"

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Example", prenom: "Test", email: "test@example.com",
  role: "STUDENT", statut: "ACTIF", langue_interface: "FR", theme_interface: "CLAIR",
  aal: "aal1",
}
const mockUseAuth = jest.fn<{ user: UserMeResponse | null; loading: boolean }, []>()
jest.mock("@/lib/context/AuthProvider", () => ({ useAuth: () => mockUseAuth() }))

function show(locale: Locale = "fr") {
  return render(<ThemeProvider><LanguageProvider initialLocale={locale}><Dashboard /></LanguageProvider></ThemeProvider>)
}
beforeEach(() => {
  localStorage.clear()
  mockUseAuth.mockReturnValue({ user: profile, loading: false })
})
describe("Student dashboard", () => {
  it("shows the confirmed profile", () => {
    show()
    expect(screen.getByRole("heading", { name: "Tableau de bord" })).toBeInTheDocument()
    expect(screen.getByText("Test Example")).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Espace étudiant" })).not.toBeInTheDocument()
  })
  it("lists role features and the module entry without fake actions", () => {
    show()
    for (const label of ["Mes modules", "Quiz", "Statistiques", "Signalements"]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument()
    }
    expect(screen.queryByRole("heading", { name: "Documents PDF" })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Quiz" }))
    expect(screen.getByRole("heading", { name: "Mes devoirs" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Mes entraînements" })).toBeInTheDocument()
    expect(screen.queryByText("Non disponible à cette étape")).not.toBeInTheDocument()
    expect(screen.queryByRole("link")).not.toBeInTheDocument()
  })
  it("does not show misleading metrics or forbidden functions", () => {
    show()
    for (const label of ["Quiz assignés", "87%", "Gestion des utilisateurs"]) {
      expect(screen.queryByText(label)).not.toBeInTheDocument()
    }
  })
  it("uses a POST logout form", () => {
    show()
    const form = screen.getByRole("button", { name: "Déconnexion" }).closest("form")
    expect(form).toHaveAttribute("method", "post")
    expect(form).toHaveAttribute("action", "/logout")
  })
  it("toggles the actual Tailwind dark class", () => {
    show()
    fireEvent.click(screen.getByRole("button", { name: "Basculer le thème" }))
    expect(document.documentElement).toHaveClass("dark")
    expect(localStorage.getItem("equiz_theme")).toBe("dark")
  })
  it("renders Arabic content and RTL", () => {
    show("ar")
    expect(screen.getByRole("heading", { name: "Tableau de bord" })).toBeInTheDocument()
    expect(screen.getByRole("main")).toHaveAttribute("dir", "ltr")
  })
  it("does not show a dashboard for an absent profile", () => {
    mockUseAuth.mockReturnValue({ user: null, loading: false })
    show()
    expect(screen.getByRole("alert")).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Tableau de bord" })).not.toBeInTheDocument()
  })
  it("rejects a profile with a different role", () => {
    mockUseAuth.mockReturnValue({ user: { ...profile, role: "TEACHER" }, loading: false })
    show()
    expect(screen.getByRole("alert")).toBeInTheDocument()
  })
})
