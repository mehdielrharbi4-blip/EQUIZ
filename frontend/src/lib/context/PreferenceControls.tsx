"use client"

import { useLanguage } from "./LanguageProvider"
import { useTheme } from "./ThemeProvider"

export function PreferenceControls() {
  const { locale, setLocale, t } = useLanguage()
  const { resolvedTheme, setTheme } = useTheme()
  const dark = resolvedTheme === "dark"
  return (
    <div className="eq-preference-pills">
      <button type="button" className="eq-control-pill" aria-label={t("theme.toggle")} aria-pressed={dark}
        title={t("theme.toggle")} onClick={() => setTheme(dark ? "light" : "dark")}>
        <span aria-hidden="true">{dark ? "☀️" : "🌙"}</span><span>{t(dark ? "theme.light" : "theme.dark")}</span>
      </button>
      <button type="button" className="eq-control-pill" aria-label={t("language.select")} title={t("language.select")}
        onClick={() => setLocale(locale === "fr" ? "en" : locale === "en" ? "ar" : "fr")}>
        <span aria-hidden="true">🌐</span><span>{locale.toUpperCase()}</span>
      </button>
    </div>
  )
}
