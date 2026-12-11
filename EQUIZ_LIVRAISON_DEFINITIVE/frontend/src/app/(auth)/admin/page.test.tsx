import { render, screen, fireEvent } from "@testing-library/react"
import Dashboard from "./dashboard"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import type { Locale } from "@/lib/i18n/translations"
import type { UserMeResponse } from "@/lib/api/auth-contract"

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Example", prenom: "Test", email: "test@example.com",
  role: "ADMIN", statut: "ACTIF", langue_interface: "FR", theme_interface: "CLAIR",
  aal: "aal2",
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
describe("Admin dashboard", () => {
  it("shows the confirmed profile", () => {
    show()
    expect(screen.getByRole("heading", { name: "Tableau de bord" })).toBeInTheDocument()
    expect(screen.getByText("Test Example")).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Espace administrateur" })).not.toBeInTheDocument()
  })
  it("lists available account, cohort and module management", () => {
    show()
    for (const label of ["Gestion des utilisateurs", "Gestion des promotions", "Administration des modules"]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument()
    }
    expect(screen.queryByText("Non disponible à cette étape")).not.toBeInTheDocument()
    expect(screen.queryByRole("link")).not.toBeInTheDocument()
  })
  it("does not show misleading metrics or forbidden functions", () => {
    show()
    for (const label of ["Gestion des quiz", "Quiz publiés", "1,234", "Générer un quiz", "Documents PDF", "Chapitres"]) {
      expect(screen.queryByText(label)).not.toBeInTheDocument()
    }
  })
  it("keeps logout visible in sections and returns home from the logo", () => {
    show()
    fireEvent.click(screen.getAllByRole("button", { name: "Gestion des utilisateurs" })[0])
    expect(screen.getByRole("button", { name: "Déconnexion" })).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "E-QUIZ" }))
    expect(screen.getByRole("heading", { name: "Administration des modules" })).toBeInTheDocument()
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
    mockUseAuth.mockReturnValue({ user: { ...profile, role: "STUDENT" }, loading: false })
    show()
    expect(screen.getByRole("alert")).toBeInTheDocument()
  })
  it("does not display a second-factor requirement", () => {
    show()
    expect(screen.queryByText(/MFA/)).not.toBeInTheDocument()
  })
  it("shows administrative content with AAL1", () => {
    mockUseAuth.mockReturnValue({ user: { ...profile, aal: "aal1" }, loading: false })
    show()
    expect(screen.getByRole("heading", { name: "Gestion des utilisateurs" })).toBeInTheDocument()
  })
  it("removes the duplicate dashboard return in promotions", () => {
    show()
    fireEvent.click(screen.getAllByRole("button", {name:"Gestion des promotions"})[0])
    expect(screen.getAllByRole("button", {name:"Tableau de bord"})).toHaveLength(1)
  })
})
