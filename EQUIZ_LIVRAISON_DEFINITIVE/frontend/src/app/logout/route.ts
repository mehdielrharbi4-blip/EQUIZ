import { createServerClient } from "@supabase/ssr"
import { NextRequest, NextResponse } from "next/server"

const noStore = { "Cache-Control": "private, no-store, max-age=0", Pragma: "no-cache", Expires: "0" }

export function GET() {
  return NextResponse.json({ code: "METHOD_NOT_ALLOWED" }, { status: 405, headers: { ...noStore, Allow: "POST" } })
}

export async function POST(request: NextRequest) {
  // Only same-origin browser POST; no logout by link, prefetch or cross-site form.
  if (request.headers.get("origin") !== request.nextUrl.origin || request.headers.get("sec-fetch-site") === "cross-site") {
    return NextResponse.json({ code: "FORBIDDEN" }, { status: 403, headers: noStore })
  }
  const success = NextResponse.redirect(new URL("/login", request.url), { status: 303, headers: noStore })
  try {
    const supabase = createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(cookiesToSet, headers) {
        cookiesToSet.forEach(({ name, value, options }) => success.cookies.set(name, value, options))
        Object.entries(headers ?? {}).forEach(([key, value]) => success.headers.set(key, value))
      },
    },
  })
    const { error } = await supabase.auth.signOut()
    if (!error) {
      Object.entries(noStore).forEach(([key, value]) => success.headers.set(key, value))
      return success
    }
  } catch { /* never report an unconfirmed logout as successful */ }
  const failure = NextResponse.json({ code: "LOGOUT_UNCONFIRMED" }, { status: 503, headers: noStore })
  success.cookies.getAll().forEach(cookie => failure.cookies.set(cookie))
  return failure
}
