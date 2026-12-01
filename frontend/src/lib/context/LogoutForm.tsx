"use client"

import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { replaceSessionPage } from "./session-navigation"

export function LogoutForm({ className }: { className?: string }) {
  const { signOut } = useAuth()
  const { t } = useLanguage()
  return <form className={className} method="post" action="/logout" onSubmit={async event => {
    event.preventDefault()
    if (await signOut()) replaceSessionPage("/login")
  }}>
    <button type="submit">{t("nav.logout")}</button>
  </form>
}
