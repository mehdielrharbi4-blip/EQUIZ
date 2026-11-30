"use client"

import type { ReactNode } from "react"
import { useAuth } from "./AuthProvider"
import type { Role } from "@/lib/api/server-auth-core"

// Additional UX guard, not the server security boundary.
// Native GET intentionally restarts the server and client session checks.
export function ProtectedClient({ children, role, profileId }: { children: ReactNode; role: Role; profileId: string }) {
  const { user, loading } = useAuth()
  if (loading) return <p role="status">Vérification de la session…</p>
  if (!user || user.id !== profileId || user.role !== role || (role === "ADMIN" && (user.aal !== "aal2" || user.mfa_required))) {
    return <main role="alert"><p>Session non confirmée ou modifiée.</p><form action="/" method="get"><button type="submit">Vérifier de nouveau</button></form></main>
  }
  return <>{children}</>
}
