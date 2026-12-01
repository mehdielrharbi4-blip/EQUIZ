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
  it("changes language and RTL in the actual document", () => {
    show()
    fireEvent.click(screen.getByRole("button", { name: "Sélectionner la langue" }))
    expect(document.documentElement).toHaveAttribute("lang", "en")
    fireEvent.click(screen.getByRole("button", { name: "Select language" }))
    expect(document.documentElement).toHaveAttribute("lang", "ar")
    expect(document.documentElement).toHaveAttribute("dir", "rtl")
    expect(localStorage.getItem("equiz_lang")).toBe("ar")
    expect(screen.getByText("طالب | unknown.key")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "اختر اللغة" }))
    expect(document.documentElement).toHaveAttribute("lang", "fr")
    expect(document.documentElement).toHaveAttribute("dir", "ltr")
  })
  it("loads stored language and theme without fake defaults", () => {
    localStorage.setItem("equiz_lang", "en")
    localStorage.setItem("equiz_theme", "dark")
    show()
    expect(screen.getByText("Student | unknown.key")).toBeInTheDocument()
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
    expect(document.documentElement).toHaveAttribute("dir", "rtl")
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
