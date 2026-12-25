import { Suspense } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"
import Dashboard from "./dashboard"

// Page checks independently of the reusable layout.
export default function AdminPage() {
  return <Suspense fallback={<AuthLoading />}><ProtectedContent role="ADMIN"><Dashboard /></ProtectedContent></Suspense>
}
