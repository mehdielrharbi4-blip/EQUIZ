import { Suspense } from "react"
import { ProtectedContent } from "@/lib/api/protected-content"
import { QuizSession, QuizSessionLoading } from "@/lib/context/QuizSession"

export const metadata = { title: "Quiz · E-QUIZ" }

export default function SessionPage() {
  return <Suspense fallback={<QuizSessionLoading />}>
    <ProtectedContent role="STUDENT"><QuizSession /></ProtectedContent>
  </Suspense>
}
