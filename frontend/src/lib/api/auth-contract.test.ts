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

}

describe("E-QUIZ auth contract", () => {
  it.each([
    ["ADMIN", "aal1"],
    ["ADMIN", "aal2"],
    ["TEACHER", "aal1"],
    ["TEACHER", "aal2"],
    ["STUDENT", "aal1"],
    ["STUDENT", "aal2"],
  ])("accepts %s / %s", (role, aal) => {
    expect(isUserMeResponse({ ...profile, role, aal })).toBe(true)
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
    ["legacy MFA flag", { ...profile, mfa_required: false }],
    ["missing AAL", { ...profile, aal: undefined }],
    ["extra field", { ...profile, username: "technical" }],
  ])("rejects %s", (_label, input) => {
    expect(isUserMeResponse(input)).toBe(false)
  })
})
