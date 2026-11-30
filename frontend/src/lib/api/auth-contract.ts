// Contrat de GET /api/auth/me/ : uniquement les profils actifs.
export interface UserMeResponse {
  id: string
  nom: string
  prenom: string
  email: string
  role: "ADMIN" | "TEACHER" | "STUDENT"
  statut: "ACTIF"
  langue_interface: "FR" | "EN" | "AR"
  theme_interface: "CLAIR" | "SOMBRE"
  aal: "aal1" | "aal2"
  mfa_required: boolean
}

const fields = [
  "id", "nom", "prenom", "email", "role", "statut",
  "langue_interface", "theme_interface", "aal", "mfa_required",
] as const

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

// Validation de structure, pas une vérification cryptographique ni une permission.
export function isUserMeResponse(value: unknown): value is UserMeResponse {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false
  }

  const p = value as Record<string, unknown>
  if (
    Object.keys(p).length !== fields.length ||
    !fields.every((key) => Object.prototype.hasOwnProperty.call(p, key))
  ) {
    return false
  }

  return (
    typeof p.id === "string" && uuid.test(p.id) &&
    typeof p.nom === "string" && p.nom.trim().length > 0 &&
    typeof p.prenom === "string" && p.prenom.trim().length > 0 &&
    typeof p.email === "string" && p.email.trim().length > 0 &&
    (p.role === "ADMIN" || p.role === "TEACHER" || p.role === "STUDENT") &&
    p.statut === "ACTIF" &&
    (p.langue_interface === "FR" || p.langue_interface === "EN" || p.langue_interface === "AR") &&
    (p.theme_interface === "CLAIR" || p.theme_interface === "SOMBRE") &&
    (p.aal === "aal1" || p.aal === "aal2") &&
    typeof p.mfa_required === "boolean" &&
    p.mfa_required === (p.role === "ADMIN" && p.aal === "aal1")
  )
}
