import { Suspense } from "react"
import { ProtectedContent } from "@/lib/api/protected-content"
import { QuizConfigurationPage, QuizSessionLoading } from "@/lib/context/QuizSession"

export const metadata = { title: "Configuration · E-QUIZ" }

export default function ConfigurationPage() {
  return <Suspense fallback={<QuizSessionLoading configuration />}>
    <ProtectedContent role="STUDENT"><QuizConfigurationPage /></ProtectedContent>
  </Suspense>
}
