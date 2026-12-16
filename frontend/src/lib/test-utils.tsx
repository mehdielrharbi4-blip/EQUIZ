"use client"

import { render, RenderOptions } from "@testing-library/react"
import { ReactElement } from "react"
import type { Locale } from "@/lib/i18n/translations"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { AuthProvider } from "@/lib/context/AuthProvider"

// Mock localStorage for jsdom
const localStorageMock = (() => {
  let store: Record<string, string> = {}
  return {
    getItem: (key: string) => store[key] || null,
    setItem: (key: string, value: string) => { store[key] = value.toString() },
    removeItem: (key: string) => { delete store[key] },
    clear: () => { store = {} },
  }
})()

Object.defineProperty(global, "localStorage", { value: localStorageMock })

// Custom render that wraps with all providers
export function renderWithProviders(
  ui: ReactElement,
  options?: Omit<RenderOptions, "wrapper"> & { initialLocale?: Locale }
) {
  const { initialLocale = "fr", ...renderOptions } = options ?? {}
  localStorage.removeItem("equiz_lang")
  return render(ui, {
    wrapper: ({ children }) => (
      <ThemeProvider>
        <LanguageProvider initialLocale={initialLocale}>
          <AuthProvider>{children}</AuthProvider>
        </LanguageProvider>
      </ThemeProvider>
    ),
    ...renderOptions,
  })
}

// Re-export everything from testing-library
export * from "@testing-library/react"