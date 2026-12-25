import { Suspense } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"
import { HistoryDashboard } from "@/lib/context/HistoryDashboard"

export const metadata = { title: "Historique · E-QUIZ" }

export default function HistoryPage() {
  return <Suspense fallback={<AuthLoading />}>
    <ProtectedContent role="STUDENT"><HistoryDashboard /></ProtectedContent>
  </Suspense>
}
