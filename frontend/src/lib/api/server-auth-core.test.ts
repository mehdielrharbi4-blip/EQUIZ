import { decideAccess, readVerifiedProfile } from "./server-auth-core"
import type { AuthResult, Role } from "./server-auth-core"
import type { UserMeResponse } from "./auth-contract"

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Test", prenom: "User", email: "test@example.com",
  role: "STUDENT", statut: "ACTIF", langue_interface: "FR", theme_interface: "CLAIR", aal: "aal1", mfa_required: false,
}
function result(role: Role, aal: "aal1" | "aal2"): AuthResult {
  return { kind: "authenticated", profile: { ...profile, role, aal, mfa_required: role === "ADMIN" && aal === "aal1" } }
}
function harness() {
  const read = jest.fn(async () => ({ data: { session: { access_token: "token" } }, error: null }))
  const verify = jest.fn(async (token: string) => { void token; return { data: { claims: { sub: "id" } }, error: null } })
  const load = jest.fn(async (token: string) => { void token; return { status: 200, ok: true, json: async () => profile } })
  return { read, verify, load, run: () => readVerifiedProfile(read, verify, load) }
}

describe("SSR authorization", () => {
  it.each(["ADMIN", "TEACHER", "STUDENT"] as Role[])("requires exact role for %s", role => {
    for (const required of ["ADMIN", "TEACHER", "STUDENT"] as Role[]) {
      const d = decideAccess(result(role, "aal2"), required)
      expect(d).toEqual(required === role ? { kind: "allow" } : { kind: "redirect", path: `/${role.toLowerCase()}` })
    }
  })
  it.each(["ADMIN", "TEACHER", "STUDENT"] as Role[])("sends AAL1 admin to MFA for %s", role => {
    expect(decideAccess(result("ADMIN", "aal1"), role)).toEqual({ kind: "redirect", path: "/mfa" })
  })
  it.each(["TEACHER", "STUDENT"] as Role[])("allows AAL1 for %s", role => {
    expect(decideAccess(result(role, "aal1"), role)).toEqual({ kind: "allow" })
  })
  it.each(["ADMIN", "TEACHER", "STUDENT"] as Role[])("home routes %s by actual role", role => {
    expect(decideAccess(result(role, "aal2"))).toEqual({ kind: "redirect", path: `/${role.toLowerCase()}` })
  })
  it("routes anonymous requests to login", () => {
    expect(decideAccess({ kind: "anonymous" }, "ADMIN")).toEqual({ kind: "redirect", path: "/login" })
  })
  it.each(["denied", "unavailable"] as const)("does not redirect or authorize %s", kind => {
    expect(decideAccess({ kind }, "ADMIN")).toEqual({ kind })
  })
})

describe("SSR verified profile", () => {
  it("verifies and forwards the exact same token", async () => {
    const h = harness()
    expect(await h.run()).toEqual({ kind: "authenticated", profile })
    expect(h.verify).toHaveBeenCalledWith("token")
    expect(h.load).toHaveBeenCalledWith("token")
  })
  it("does not fetch Django on an absent session", async () => {
    const verify = jest.fn(), load = jest.fn()
    expect(await readVerifiedProfile(async () => ({ data: { session: null }, error: null }), verify, load)).toEqual({ kind: "anonymous" })
    expect(verify).not.toHaveBeenCalled(); expect(load).not.toHaveBeenCalled()
  })
  it("refuses an invalid signature before calling Django", async () => {
    const h = harness()
    const load = jest.fn()
    expect(await readVerifiedProfile(h.read, async () => ({ data: null, error: { name: "AuthInvalidJwtError" } }), load)).toEqual({ kind: "anonymous" })
    expect(load).not.toHaveBeenCalled()
  })
  it("does not turn a verification outage into a logout", async () => {
    const h = harness()
    expect(await readVerifiedProfile(h.read, async () => ({ data: null, error: { status: 503 } }), h.load)).toEqual({ kind: "unavailable" })
    expect(h.load).not.toHaveBeenCalled()
  })
  it("refuses a claim response without subject", async () => {
    const h = harness()
    expect(await readVerifiedProfile(h.read, async () => ({ data: { claims: {} }, error: null }), h.load)).toEqual({ kind: "anonymous" })
    expect(h.load).not.toHaveBeenCalled()
  })
  it.each([401,403,500,503])("handles Django HTTP %i", async status => {
    const h = harness()
    h.load.mockResolvedValueOnce({ status, ok: false, json: async () => profile })
    expect(await h.run()).toEqual({ kind: status < 500 ? "denied" : "unavailable" })
  })
  it("fails closed on an invalid profile", async () => {
    const h = harness()
    const load = async () => ({ status: 200, ok: true, json: async () => ({ ...profile, role: "Administrator" }) })
    expect(await readVerifiedProfile(h.read, h.verify, load)).toEqual({ kind: "unavailable" })
  })
  it("handles a network rejection", async () => {
    const h = harness()
    h.load.mockRejectedValueOnce(new Error("offline"))
    expect(await h.run()).toEqual({ kind: "unavailable" })
  })
  it("handles a session read rejection", async () => {
    const h = harness()
    h.read.mockRejectedValueOnce(new Error("offline"))
    expect(await h.run()).toEqual({ kind: "unavailable" })
    expect(h.verify).not.toHaveBeenCalled()
  })
})
