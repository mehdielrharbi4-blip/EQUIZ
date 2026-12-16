"use client"

import { useEffect } from "react"
import type { ReactNode } from "react"
import { LogoutForm } from "./LogoutForm"
import { SessionExit } from "./SessionExit"
import { SessionLoading } from "./SessionLoading"
import { useLanguage } from "./LanguageProvider"
import { useAuth } from "./AuthProvider"
import type { Role } from "@/lib/api/server-auth-core"

// Additional UX guard, not the server security boundary.
// Native GET intentionally restarts the server and client session checks.
export function ProtectedClient({ children, role, profileId }: { children: ReactNode; role: Role; profileId: string }) {
  const { user, loading, error, logoutPending } = useAuth()
  const { t } = useLanguage()
  useEffect(() => {
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload()
    }
    window.addEventListener("pageshow", onPageShow)
    return () => window.removeEventListener("pageshow", onPageShow)
  }, [])
  if (logoutPending) return <SessionExit />
  if (loading) return <SessionLoading />
  if (!user || user.id !== profileId || user.role !== role) {
    return <main role="alert"><p>{error ? t("auth.server_error") : t("ui.session_changed")}</p><LogoutForm className="eq-user-secondary" /><form action="/" method="get"><button type="submit">{t("nav.dashboard")}</button></form></main>
  }
  return <>{children}</>
}
