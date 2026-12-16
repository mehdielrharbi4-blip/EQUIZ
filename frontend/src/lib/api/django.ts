import "server-only"
import { connection } from "next/server"
import { cache } from "react"
import { createClient } from "@/lib/supabase/server"
import { readVerifiedProfile } from "./server-auth-core"
import type { AuthResult } from "./server-auth-core"

export type { UserMeResponse } from "./auth-contract"

// Server-render request memoization only; no persistent/shared cache.
export const getUserMe = cache(async (): Promise<AuthResult> => {
  await connection()
  try {
    const supabase = await createClient()
    const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")
    return await readVerifiedProfile(
      () => supabase.auth.getSession(),
      (token) => supabase.auth.getClaims(token),
      (token) => fetch(`${base}/api/auth/me/`, {
        method: "GET",
        headers: { Authorization: `Bearer ${token}`, Accept: "application/json" },
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(10000),
      }),
    )
  } catch {
    return { kind: "unavailable" }
  }
})
