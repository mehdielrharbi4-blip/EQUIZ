"use client"

import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { replaceSessionPage } from "./session-navigation"

export function LogoutForm({ className, iconOnly = false }: { className?: string; iconOnly?: boolean }) {
  const { signOut } = useAuth()
  const { t } = useLanguage()
  return <form className={className} method="post" action="/logout" onSubmit={async event => {
    event.preventDefault()
    if (await signOut()) replaceSessionPage("/login")
  }}>
    <button type="submit" aria-label={t("nav.logout")} title={iconOnly ? t("nav.logout") : undefined}>{iconOnly ? <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5M9 12h12m-4-4 4 4-4 4"/></svg> : t("nav.logout")}</button>
  </form>
}
