import { Suspense } from "react"
import { AuthLoading, ProtectedContent } from "@/lib/api/protected-content"
import Dashboard from "./dashboard"

// Page checks independently of the reusable layout.
export default function StudentPage() {
  return <Suspense fallback={<AuthLoading />}><ProtectedContent role="STUDENT"><Dashboard /></ProtectedContent></Suspense>
}
