import { isUserMeResponse } from "./auth-contract"
import type { UserMeResponse } from "./auth-contract"

const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222",
  nom: "Test",
  prenom: "User",
  email: "test@test.com",
  role: "STUDENT",
  statut: "ACTIF",
  langue_interface: "FR",
  theme_interface: "CLAIR",
  aal: "aal1",
  mfa_required: false,
}

describe("E-QUIZ auth contract", () => {
  it.each([
    ["ADMIN", "aal1", true],
    ["ADMIN", "aal2", false],
    ["TEACHER", "aal1", false],
    ["TEACHER", "aal2", false],
    ["STUDENT", "aal1", false],
    ["STUDENT", "aal2", false],
  ])("accepts %s / %s / MFA %s", (role, aal, mfa_required) => {
    expect(isUserMeResponse({ ...profile, role, aal, mfa_required })).toBe(true)
  })

  it("accepts Arabic and dark theme preferences", () => {
    expect(isUserMeResponse({
      ...profile, langue_interface: "AR", theme_interface: "SOMBRE",
    })).toBe(true)
  })

  it.each([
    ["null", null],
    ["array", []],
    ["missing fields", { id: profile.id }],
    ["invalid UUID", { ...profile, id: "1" }],
    ["label instead of code", { ...profile, role: "Étudiant" }],
    ["inactive status", { ...profile, statut: "INVITE" }],
    ["unknown language", { ...profile, langue_interface: "XX" }],
    ["unknown theme", { ...profile, theme_interface: "dark" }],
    ["invalid AAL", { ...profile, aal: "aal3" }],
    ["inconsistent flag", { ...profile, role: "ADMIN", mfa_required: false }],
    ["non-boolean flag", { ...profile, mfa_required: "false" }],
    ["extra field", { ...profile, username: "technical" }],
  ])("rejects %s", (_label, input) => {
    expect(isUserMeResponse(input)).toBe(false)
  })
})
