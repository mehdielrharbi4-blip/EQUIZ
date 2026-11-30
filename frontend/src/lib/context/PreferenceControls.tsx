"use client"
import { useLanguage } from "./LanguageProvider"
import { useTheme } from "./ThemeProvider"
import { localeNames, locales } from "@/lib/i18n/translations"
import type { Locale } from "@/lib/i18n/translations"

export function PreferenceControls() {
  const { locale, setLocale, t } = useLanguage()
  const { resolvedTheme, setTheme } = useTheme()
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="flex items-center gap-2 text-sm">
        {t("language.select")}
        <select className="rounded border bg-background text-foreground p-2" value={locale}
          onChange={event => {
            const value = event.target.value as Locale
            if (locales.includes(value)) setLocale(value)
          }}>
          {locales.map(value => <option key={value} value={value}>{localeNames[value]}</option>)}
        </select>
      </label>
      <button type="button" aria-label={t("theme.toggle")} aria-pressed={resolvedTheme === "dark"}
        onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
        className="rounded border p-2 text-sm">
        {t(resolvedTheme === "dark" ? "theme.light" : "theme.dark")}
      </button>
    </div>
  )
}
