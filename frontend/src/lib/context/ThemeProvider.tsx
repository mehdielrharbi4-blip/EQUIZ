"use client"

import { createContext, useContext, useEffect, useState, useSyncExternalStore } from "react"
import type { ReactNode } from "react"
import { createPreferenceStore } from "./preference-store"

export type Theme = "light" | "dark" | "system"
interface ThemeContextType {
  theme: Theme
  setTheme: (theme: Theme) => void
  resolvedTheme: "light" | "dark"
}
const ThemeContext = createContext<ThemeContextType | undefined>(undefined)
const isTheme = (value: string): value is Theme => value === "light" || value === "dark" || value === "system"
const query = "(prefers-color-scheme: dark)"
function subscribeSystem(listener: () => void) {
  const media = window.matchMedia(query)
  media.addEventListener("change", listener)
  return () => media.removeEventListener("change", listener)
}
function systemDark() { return typeof window !== "undefined" && window.matchMedia(query).matches }
function serverDark() { return false }

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [store] = useState(() => createPreferenceStore<Theme>("equiz_theme", "system", isTheme))
  const theme = useSyncExternalStore(store.subscribe, store.getSnapshot, store.getServerSnapshot)
  const dark = useSyncExternalStore(subscribeSystem, systemDark, serverDark)
  const resolvedTheme = theme === "system" ? (dark ? "dark" : "light") : theme
  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle("dark", resolvedTheme === "dark")
    root.dataset.theme = resolvedTheme
    root.style.colorScheme = resolvedTheme
  }, [resolvedTheme])
  return <ThemeContext.Provider value={{ theme, setTheme: store.set, resolvedTheme }}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const context = useContext(ThemeContext)
  if (context === undefined) throw new Error("useTheme must be used within a ThemeProvider")
  return context
}
