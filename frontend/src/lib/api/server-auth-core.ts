import { isUserMeResponse } from "./auth-contract"
import type { UserMeResponse } from "./auth-contract"

export type AuthResult =
  | { kind: "authenticated"; profile: UserMeResponse }
  | { kind: "anonymous" | "denied" | "unavailable" }

type AuthFailure = { name?: string; status?: number; code?: string }
type SessionReader = () => Promise<{ data: { session: { access_token: string } | null }; error: AuthFailure | null }>
type TokenVerifier = (token: string) => Promise<{ data: { claims: { sub?: unknown } } | null; error: AuthFailure | null }>

function classify(error: AuthFailure): AuthResult {
  if (error.name === "AuthSessionMissingError" || error.name === "AuthInvalidJwtError" ||
      error.status === 400 || error.status === 401 || error.status === 403 ||
      error.code === "session_not_found" || error.code === "refresh_token_not_found" ||
      error.code === "refresh_token_already_used" || error.code === "bad_jwt") {
    return { kind: "anonymous" }
  }
  return { kind: "unavailable" }
}

// A single explicit token is verified and forwarded; never trust session.user.
export async function readVerifiedProfile(
  readSession: SessionReader,
  verifyToken: TokenVerifier,
  load: (token: string) => Promise<Pick<Response, "status" | "ok" | "json">>,
): Promise<AuthResult> {
  try {
    const session = await readSession()
    if (session.error) return classify(session.error)
    const token = session.data.session?.access_token
    if (!token || typeof token !== "string") return { kind: "anonymous" }
    const verified = await verifyToken(token)
    if (verified.error) return classify(verified.error)
    if (typeof verified.data?.claims.sub !== "string" || !verified.data.claims.sub) {
      return { kind: "anonymous" }
    }
    const response = await load(token)
    if (response.status === 401 || response.status === 403) return { kind: "denied" }
    if (!response.ok) return { kind: "unavailable" }
    const profile: unknown = await response.json()
    return isUserMeResponse(profile) ? { kind: "authenticated", profile } : { kind: "unavailable" }
  } catch {
    return { kind: "unavailable" }
  }
}

export type Role = UserMeResponse["role"]
export type AccessDecision = { kind: "allow" } | { kind: "redirect"; path: "/login" | "/mfa" | "/admin" | "/teacher" | "/student" } | { kind: "unavailable" | "denied" }

export function decideAccess(result: AuthResult, requiredRole?: Role): AccessDecision {
  if (result.kind === "anonymous") return { kind: "redirect", path: "/login" }
  if (result.kind !== "authenticated") return { kind: result.kind }
  const { profile } = result
  if (profile.role === "ADMIN" && (profile.aal !== "aal2" || profile.mfa_required)) {
    return { kind: "redirect", path: "/mfa" }
  }
  if (requiredRole === profile.role) return { kind: "allow" }
  const path = profile.role === "ADMIN" ? "/admin" : profile.role === "TEACHER" ? "/teacher" : "/student"
  return { kind: "redirect", path }
}
