import { render, screen, fireEvent, act } from "@testing-library/react"
import { LanguageProvider, useLanguage } from "./LanguageProvider"
import { ThemeProvider } from "./ThemeProvider"
import { PreferenceControls } from "./PreferenceControls"
import { createPreferenceStore } from "./preference-store"

function TranslationProbe() {
  const { t } = useLanguage()
  return <p>{t("role.student")} | {t("unknown.key")}</p>
}
function show() {
  return render(<ThemeProvider><LanguageProvider><PreferenceControls /><TranslationProbe /></LanguageProvider></ThemeProvider>)
}
beforeEach(() => {
  localStorage.clear()
  document.documentElement.classList.remove("dark")
})
afterEach(() => { jest.restoreAllMocks() })

describe("Browser preferences", () => {
  it("uses translations and keeps an unknown key as a string", () => {
    show()
    expect(screen.getByText("Étudiant | unknown.key")).toBeInTheDocument()
  })
  it("locks French despite an old Arabic preference and removes the selector", () => {
    localStorage.setItem("equiz_lang", "ar")
    show()
    expect(screen.queryByRole("button", { name: "Sélectionner la langue" })).not.toBeInTheDocument()
    expect(screen.getByText("Étudiant | unknown.key")).toBeInTheDocument()
    expect(document.documentElement).toHaveAttribute("lang", "fr")
    expect(document.documentElement).toHaveAttribute("dir", "ltr")
  })
  it("loads stored language and theme without fake defaults", () => {
    localStorage.setItem("equiz_lang", "en")
    localStorage.setItem("equiz_theme", "dark")
    show()
    expect(screen.getByText("Étudiant | unknown.key")).toBeInTheDocument()
    expect(document.documentElement).toHaveClass("dark")
    expect(document.documentElement).toHaveAttribute("data-theme", "dark")
  })
  it("ignores corrupt values", () => {
    localStorage.setItem("equiz_lang", "broken")
    localStorage.setItem("equiz_theme", "broken")
    show()
    expect(document.documentElement).toHaveAttribute("lang", "fr")
    expect(document.documentElement).not.toHaveClass("dark")
  })
  it("persists two successive theme toggles", () => {
    show()
    const button = screen.getByRole("button", { name: "Basculer le thème" })
    fireEvent.click(button)
    expect(document.documentElement).toHaveClass("dark")
    fireEvent.click(button)
    expect(document.documentElement).not.toHaveClass("dark")
    expect(localStorage.getItem("equiz_theme")).toBe("light")
  })
  it("responds to a storage event from another tab", () => {
    show()
    act(() => {
      localStorage.setItem("equiz_lang", "ar")
      window.dispatchEvent(new StorageEvent("storage", { key: "equiz_lang", newValue: "ar" }))
    })
    expect(document.documentElement).toHaveAttribute("dir", "ltr")
  })
  it("keeps a temporary preference when localStorage is blocked", () => {
    const store = createPreferenceStore<"fr" | "ar">("equiz_lang", "fr", (v): v is "fr" | "ar" => v === "fr" || v === "ar")
    jest.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked") })
    jest.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked") })
    expect(store.getSnapshot()).toBe("fr")
    store.set("ar")
    expect(store.getSnapshot()).toBe("ar")
    expect(store.getServerSnapshot()).toBe("fr")
  })
  it("removes the storage subscription on cleanup", () => {
    const store = createPreferenceStore<"fr" | "ar">("equiz_lang", "fr", (v): v is "fr" | "ar" => v === "fr" || v === "ar")
    const listener = jest.fn()
    const unsubscribe = store.subscribe(listener)
    store.set("ar")
    expect(listener).toHaveBeenCalledTimes(1)
    unsubscribe()
    store.set("fr")
    expect(listener).toHaveBeenCalledTimes(1)
  })
})

it("icon-only theme control preserves the accessible name and action", () => {
  render(<ThemeProvider><LanguageProvider><PreferenceControls iconOnly /></LanguageProvider></ThemeProvider>)
  const button=screen.getByRole("button", {name:"Basculer le thème"})
  expect(button).toHaveTextContent(/^$/)
  fireEvent.click(button)
  expect(button).toHaveAttribute("aria-pressed","true")
})
