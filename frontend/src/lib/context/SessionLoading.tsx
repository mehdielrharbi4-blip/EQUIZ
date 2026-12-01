"use client"

import { useLanguage } from "./LanguageProvider"

export function SessionLoading() {
  const { t, direction } = useLanguage()
  return <main dir={direction} className="eq-session-loading">
    <div className="eq-session-card" role="status" aria-live="polite">
      <span className="eq-session-logo">E-QUIZ</span>
      <span className="eq-session-spinner" aria-hidden="true" />
      <span>{t("common.loading")}</span>
    </div>
  </main>
}
