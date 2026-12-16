import { NextResponse, type NextRequest } from "next/server"
import { getUserMe } from "@/lib/api/django"

const headers = { "Cache-Control": "private, no-store, max-age=0", Pragma: "no-cache" }

// No arbitrary upstream proxy. Only the existing profile read is exposed.
export async function GET(_request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params
  if (path.length !== 2 || path[0] !== "auth" || path[1] !== "me") {
    return NextResponse.json({ code: "NOT_FOUND" }, { status: 404, headers })
  }
  const result = await getUserMe()
  if (result.kind === "authenticated") return NextResponse.json(result.profile, { headers })
  const status = result.kind === "anonymous" ? 401 : result.kind === "denied" ? 403 : 503
  return NextResponse.json({ code: result.kind.toUpperCase() }, { status, headers })
}

function methodNotAllowed() {
  return NextResponse.json({ code: "METHOD_NOT_ALLOWED" }, { status: 405, headers: { ...headers, Allow: "GET" } })
}
export const POST = methodNotAllowed
export const PUT = methodNotAllowed
export const PATCH = methodNotAllowed
export const DELETE = methodNotAllowed
