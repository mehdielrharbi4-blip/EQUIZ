import { Suspense } from "react"
import { getUserMe } from "@/lib/api/django"
import { decideAccess } from "@/lib/api/server-auth-core"
import { AuthLoading, AccessFailure } from "@/lib/api/protected-content"
import { redirect } from "next/navigation"

async function HomeDestination() {
  const result = await getUserMe()
  const decision = decideAccess(result)
  if (decision.kind === "redirect") redirect(decision.path)
  return <AccessFailure kind={decision.kind === "denied" ? "denied" : "unavailable"} />
}

export default function HomePage() {
  return <Suspense fallback={<AuthLoading />}><HomeDestination /></Suspense>
}
