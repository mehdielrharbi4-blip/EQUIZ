import { render, screen, fireEvent, within } from "@testing-library/react"
import Dashboard from "./dashboard"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import type { Locale } from "@/lib/i18n/translations"
import type { UserMeResponse } from "@/lib/api/auth-contract"

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Example", prenom: "Test", email: "test@example.com",
  role: "TEACHER", statut: "ACTIF", langue_interface: "FR", theme_interface: "CLAIR",
  aal: "aal1",
}
const mockUseAuth = jest.fn<{ user: (UserMeResponse & { session?: { access_token: string } }) | null; loading: boolean }, []>()
jest.mock("@/lib/context/AuthProvider", () => ({ useAuth: () => mockUseAuth() }))

jest.mock("@/lib/context/ModuleWorkspace", () => ({
  ModuleWorkspace: ({mode,onOpenSection}: {mode: string;onOpenSection:(s:string,id?:string)=>void}) => <div data-testid="module-workspace">{mode}{mode==="modules"&&<><button onClick={()=>onOpenSection("chapters","m")}>Mes chapitres</button><button onClick={()=>onOpenSection("documents","m")}>Mes documents PDF</button></>}</div>,
}))

function show(locale: Locale = "fr") {
  return render(<ThemeProvider><LanguageProvider initialLocale={locale}><Dashboard /></LanguageProvider></ThemeProvider>)
}
beforeEach(() => {
  localStorage.clear()
  mockUseAuth.mockReturnValue({ user: profile, loading: false })
})
describe("Teacher dashboard", () => {
  it("shows the confirmed profile", () => {
    show()
    expect(screen.getByRole("heading", { name: "Tableau de bord" })).toBeInTheDocument()
    expect(screen.getByText("Test Example")).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Espace enseignant" })).not.toBeInTheDocument()
  })
  it("lists role features and the module entry without fake actions", () => {
    show()
    for (const label of ["Mes modules", "Statistiques", "Signalements"]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument()
    }
    expect(screen.queryByText("Non disponible à cette étape")).not.toBeInTheDocument()
    expect(screen.queryByRole("link")).not.toBeInTheDocument()
    const nav = within(screen.getByRole("navigation"))
    expect(nav.getAllByRole("button").map(button => button.textContent)).toEqual(["Tableau de bord", "Mes modules", "Quiz · Devoirs", "Statistiques", "Signalements"])
    expect(screen.queryByText("Types de questions autorisés")).not.toBeInTheDocument()
  })
  it("opens distinct chapter and document workspaces", () => {
    mockUseAuth.mockReturnValue({ user: { ...profile, session: { access_token: "test-token" } }, loading: false })
    show()
    const nav = within(screen.getByRole("navigation"))
    for (const label of ["Mes chapitres", "Mes documents PDF"]) {
      const button = nav.getByRole("button", { name: "Mes modules" })
      fireEvent.click(button)
      fireEvent.click(screen.getByRole("button", { name: label }))
      expect(button).toHaveAttribute("aria-current", "page")
      expect(screen.getByTestId("module-workspace")).toHaveTextContent(label === "Mes chapitres" ? "chapters" : "documents")
    }
  })
  it("does not show misleading metrics or forbidden functions", () => {
    show()
    for (const label of ["Créer un quiz", "Quiz créés", "78%", "Générer un quiz"]) {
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
    mockUseAuth.mockReturnValue({ user: { ...profile, role: "STUDENT" }, loading: false })
    show()
    expect(screen.getByRole("alert")).toBeInTheDocument()
  })
})
