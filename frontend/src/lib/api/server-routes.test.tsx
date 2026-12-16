import type { NextRequest } from "next/server"
import { isValidElement } from "react"
import { ProtectedContent, AccessFailure } from "./protected-content"
import { ProtectedClient } from "@/lib/context/ProtectedClient"
import { GET as profileGet, POST as profilePost } from "@/app/api/django/[...path]/route"
import { GET as logoutGet, POST as logoutPost } from "@/app/logout/route"
import type { AuthResult } from "./server-auth-core"
import type { UserMeResponse } from "./auth-contract"

const mockGetUserMe = jest.fn<Promise<AuthResult>, []>()
const mockRedirect = jest.fn((path: string) => { throw new Error(`REDIRECT:${path}`) })
const mockSignOut = jest.fn()
const mockCreateServerClient = jest.fn()

jest.mock("server-only", () => ({}), { virtual: true })
jest.mock("./django", () => ({ getUserMe: () => mockGetUserMe() }))
jest.mock("next/navigation", () => ({ redirect: (path: string) => mockRedirect(path) }))
jest.mock("@supabase/ssr", () => ({ createServerClient: (...args: unknown[]) => mockCreateServerClient(...args) }))
// Deliberately mock only the framework HTTP response adapter in these unit tests.
jest.mock("next/server", () => {
  function make(body: unknown, init: { status?: number; headers?: Record<string, string> } = {}) {
    const values: { name: string; value: string }[] = []
    return { body, status: init.status ?? 200, headers: new Headers(init.headers), cookies: {
      getAll: () => values, set: (name: string | { name: string; value: string }, value?: string) => {
        values.push(typeof name === "string" ? { name, value: value ?? "" } : name)
      },
    } }
  }
  return { NextResponse: { json: make, redirect: (url: URL, init: { status?: number; headers?: Record<string, string> }) => {
    const response = make(null, init); response.headers.set("location", url.href); return response
  } } }
})

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Test", prenom: "User", email: "test@example.com",
  role: "STUDENT", statut: "ACTIF", langue_interface: "FR", theme_interface: "CLAIR", aal: "aal1",
}
function request(origin = "http://localhost:3000", fetchSite = "same-origin"): NextRequest {
  return { url: "http://localhost:3000/logout", nextUrl: { origin: "http://localhost:3000" },
    headers: new Headers({ origin, "sec-fetch-site": fetchSite }), cookies: { getAll: () => [] } } as unknown as NextRequest
}
function params(...path: string[]) { return { params: Promise.resolve({ path }) } }
beforeEach(() => {
  jest.clearAllMocks()
  mockGetUserMe.mockResolvedValue({ kind: "authenticated", profile })
  mockSignOut.mockResolvedValue({ error: null })
  mockCreateServerClient.mockReturnValue({ auth: { signOut: mockSignOut } })
})

describe("protected server content", () => {
  it("returns a gate bound to the verified profile", async () => {
    const element = await ProtectedContent({ role: "STUDENT", children: <p>private</p> })
    expect(isValidElement(element)).toBe(true)
    expect(element.type).toBe(ProtectedClient)
    expect(element.props).toMatchObject({ role: "STUDENT", profileId: profile.id })
  })
  it("redirects a wrong role before returning private content", async () => {
    await expect(ProtectedContent({ role: "ADMIN", children: <p>private</p> })).rejects.toThrow("REDIRECT:/student")
  })
  it("allows ADMIN after a valid password session", async () => {
    mockGetUserMe.mockResolvedValueOnce({ kind: "authenticated", profile: { ...profile, role: "ADMIN" } })
    const element = await ProtectedContent({ role: "ADMIN", children: <p>private</p> })
    expect(element.type).toBe(ProtectedClient)
    expect(element.props).toMatchObject({ role: "ADMIN", profileId: profile.id })
  })
  it.each(["denied", "unavailable"] as const)("renders only a failure view on %s", async kind => {
    mockGetUserMe.mockResolvedValueOnce({ kind })
    const element = await ProtectedContent({ role: "STUDENT", children: <p>private</p> })
    expect(element.type).toBe(AccessFailure)
    expect(element.props).toEqual({ kind })
    expect(mockRedirect).not.toHaveBeenCalled()
  })
})

describe("restricted API", () => {
  it("refuses arbitrary upstream paths without reading auth", async () => {
    const response = await profileGet(request(), params("admin", "users"))
    expect(response.status).toBe(404)
    expect(mockGetUserMe).not.toHaveBeenCalled()
  })
  it("refuses writes", () => {
    expect(profilePost().status).toBe(405)
    expect(mockGetUserMe).not.toHaveBeenCalled()
  })
  it("returns the confirmed profile with no-store", async () => {
    const response = await profileGet(request(), params("auth", "me"))
    expect(response.status).toBe(200)
    expect(response.headers.get("cache-control")).toContain("no-store")
  })
  it.each([["anonymous", 401], ["denied", 403], ["unavailable", 503]] as const)("maps %s to %i", async (kind, status) => {
    mockGetUserMe.mockResolvedValueOnce({ kind })
    const response = await profileGet(request(), params("auth", "me"))
    expect(response.status).toBe(status)
    expect(response.headers.get("cache-control")).toContain("no-store")
  })
})

describe("logout endpoint", () => {
  it("does not logout by GET", () => {
    expect(logoutGet().status).toBe(405)
    expect(mockCreateServerClient).not.toHaveBeenCalled()
  })
  it.each([["https://example.invalid", "cross-site"], ["http://localhost:3000", "cross-site"], ["", "same-origin"]])("rejects origin %s / %s", async (origin, site) => {
    expect((await logoutPost(request(origin, site))).status).toBe(403)
    expect(mockSignOut).not.toHaveBeenCalled()
  })
  it("redirects only after confirmed logout", async () => {
    const response = await logoutPost(request())
    expect(response.status).toBe(303)
    expect(response.headers.get("location")).toBe("http://localhost:3000/login")
    expect(response.headers.get("cache-control")).toContain("no-store")
  })
  it("reports SDK failure instead of redirecting", async () => {
    mockSignOut.mockResolvedValueOnce({ error: { message: "offline" } })
    const response = await logoutPost(request())
    expect(response.status).toBe(503)
    expect(response.headers.get("location")).toBeNull()
  })
})
