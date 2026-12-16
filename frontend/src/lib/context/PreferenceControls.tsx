"use client"

import { useLanguage } from "./LanguageProvider"
import { useTheme } from "./ThemeProvider"

export function PreferenceControls({iconOnly=false}:{iconOnly?:boolean}={}) {
  const { t } = useLanguage()
  const { resolvedTheme, setTheme } = useTheme()
  const dark = resolvedTheme === "dark"
  return (
    <div className="eq-preference-pills">
      <button type="button" className="eq-control-pill" aria-label={t("theme.toggle")} aria-pressed={dark}
        title={t("theme.toggle")} onClick={() => setTheme(dark ? "light" : "dark")}>
        <svg className="eq-theme-icon" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{dark ? <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></> : <path d="M20.9 13.35A9 9 0 0 1 10.65 3.1 9 9 0 1 0 20.9 13.35Z"/>}</svg>{!iconOnly&&<span>{t(dark ? "theme.light" : "theme.dark")}</span>}
      </button>
    </div>
  )
}
