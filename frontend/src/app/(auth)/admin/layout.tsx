import { Suspense, type ReactNode } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <Suspense fallback={<AuthLoading />}><ProtectedContent role="ADMIN">{children}</ProtectedContent></Suspense>
}
