"use client"

import Link from "next/link"
import { useState } from "react"
import { useAuth } from "./AuthProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"
import { QuizWorkspace } from "./QuizWorkspace"
import { QuizAttemptWorkspace, type AttemptTicket } from "./QuizAttempts"

export function QuizSessionLoading() {
  return <WorkspaceLoading label="Chargement du quiz…" />
}

export function QuizConfigurationPage() {
  const { user, loading } = useAuth()
  const [busy, setBusy] = useState(false)
  if (loading) return <QuizSessionLoading />
  if (user?.role !== "STUDENT" || !user.session?.access_token) return <p role="alert">Connectez-vous à votre compte étudiant.</p>
  return <main className="eq-content">
    {!busy && <Link href="/student" className="eq-user-secondary">Retour à l’espace étudiant</Link>}
    <QuizFlow token={user.session.access_token} onBusy={setBusy} />
  </main>
}

export function QuizFlow({ token, onBusy, onHistory }: { token: string; onBusy?: (busy: boolean) => void; onHistory?: () => void }) {
  const [ticket, setTicket] = useState<AttemptTicket | null>(null)
  return <>
    <div hidden={!!ticket}><QuizWorkspace token={token} onStart={result => { setTicket(result); onBusy?.(true) }} /></div>
    {ticket && <QuizAttemptWorkspace key={ticket.id} ticket={ticket} token={token}
      onExit={() => { setTicket(null); onBusy?.(false); onHistory?.() }} />}
  </>
}
