import { Suspense, type ReactNode } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"

export default function TeacherLayout({ children }: { children: ReactNode }) {
  return <Suspense fallback={<AuthLoading />}><ProtectedContent role="TEACHER">{children}</ProtectedContent></Suspense>
}
