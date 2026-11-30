import { Suspense, type ReactNode } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"

export default function StudentLayout({ children }: { children: ReactNode }) {
  return <Suspense fallback={<AuthLoading />}><ProtectedContent role="STUDENT">{children}</ProtectedContent></Suspense>
}
