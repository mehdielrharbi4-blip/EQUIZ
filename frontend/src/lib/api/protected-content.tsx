import "server-only"
import type { ReactNode } from "react"
import { redirect } from "next/navigation"
import { getUserMe } from "./django"
import { decideAccess, type Role } from "./server-auth-core"
import { ProtectedClient } from "@/lib/context/ProtectedClient"
import { SessionLoading } from "@/lib/context/SessionLoading"

export function AccessFailure({ kind }: { kind: "denied" | "unavailable" }) {
  return <main className="p-8" role="alert">
    <h1>{kind === "denied" ? "Accès refusé" : "Service temporairement indisponible"}</h1>
    <p>{kind === "denied" ? "Le compte E-QUIZ n’a pas été confirmé." : "La session n’a pas pu être vérifiée. Réessayez sans vous déconnecter."}</p>
    <a href={kind === "denied" ? "/login" : "/"}>{kind === "denied" ? "Retour à la connexion" : "Réessayer"}</a>
  </main>
}

export function AuthLoading() { return <SessionLoading /> }

export async function ProtectedContent({ role, children }: { role: Role; children: ReactNode }) {
  const result = await getUserMe()
  const decision = decideAccess(result, role)
  if (decision.kind === "redirect") redirect(decision.path)
  if (decision.kind === "denied" || decision.kind === "unavailable") return <AccessFailure kind={decision.kind} />
  if (result.kind !== "authenticated") return <AccessFailure kind="unavailable" />
  return <ProtectedClient role={role} profileId={result.profile.id}>{children}</ProtectedClient>
}
