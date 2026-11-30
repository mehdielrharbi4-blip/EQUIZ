"use client"

import { createContext, useContext, useEffect, useState, useSyncExternalStore } from "react"
import type { ReactNode } from "react"
import { getDirection, getTranslation } from "@/lib/i18n/translations"
import type { Locale, TranslationKey } from "@/lib/i18n/translations"
import { createPreferenceStore } from "./preference-store"

interface LanguageContextType {
  locale: Locale
  setLocale: (locale: Locale) => void
  direction: "ltr" | "rtl"
  t: (key: string) => string
}
const LanguageContext = createContext<LanguageContextType | undefined>(undefined)
const isLocale = (value: string): value is Locale => value === "fr" || value === "en" || value === "ar"

export function LanguageProvider({ children, initialLocale = "fr" }: {
  children: ReactNode
  initialLocale?: Locale
}) {
  const [store] = useState(() => createPreferenceStore("equiz_lang", initialLocale, isLocale))
  const locale = useSyncExternalStore(store.subscribe, store.getSnapshot, store.getServerSnapshot)
  const direction = getDirection(locale)
  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = direction
  }, [locale, direction])
  return (
    <LanguageContext.Provider value={{
      locale, direction, setLocale: store.set,
      t: key => getTranslation(locale, key as TranslationKey),
    }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (context === undefined) throw new Error("useLanguage must be used within a LanguageProvider")
  return context
}

export function useLocale() {
  return useLanguage().locale
}
