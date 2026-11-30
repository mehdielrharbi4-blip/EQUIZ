"use client"

import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { PreferenceControls } from "./PreferenceControls"
import type { TranslationKey } from "@/lib/i18n/translations"

type Role = "ADMIN" | "TEACHER" | "STUDENT"
const content: Record<Role, { title: TranslationKey; label: TranslationKey; items: TranslationKey[] }> = {
  ADMIN: { title: "ui.admin_title", label: "role.admin", items: [
    "ui.admin_users", "ui.admin_promotions", "ui.admin_modules", "ui.admin_security",
  ] },
  TEACHER: { title: "ui.teacher_title", label: "role.teacher", items: [
    "ui.teacher_modules", "ui.teacher_documents", "ui.teacher_chapters", "ui.teacher_types", "ui.teacher_progress",
  ] },
  STUDENT: { title: "ui.student_title", label: "role.student", items: [
    "ui.student_courses", "ui.student_generate", "ui.student_corrections", "ui.student_progress",
  ] },
}

// Presentation only. The enclosing server page and Django enforce access.
export function RoleDashboard({ role }: { role: Role }) {
  const { user, loading } = useAuth()
  const { t, direction } = useLanguage()
  if (loading) return <p role="status">{t("common.loading")}</p>
  if (!user || user.role !== role || (role === "ADMIN" && (user.aal !== "aal2" || user.mfa_required))) {
    return <p role="alert">{t("ui.session_changed")}</p>
  }
  const spec = content[role]
  return (
    <main dir={direction} className="mx-auto max-w-5xl w-full p-6 space-y-6">
      <header className="flex flex-wrap justify-between items-center gap-4 border-b pb-4">
        <div><p className="font-bold">E-QUIZ</p><p>{t(spec.label)}</p></div>
        <form method="post" action="/logout">
          <button type="submit" className="rounded border px-4 py-2">{t("nav.logout")}</button>
        </form>
      </header>
      <section className="space-y-2">
        <h1 className="text-2xl font-bold">{t(spec.title)}</h1>
        <p>{user.prenom} {user.nom}</p>
        {role === "ADMIN" && <p>{t("ui.mfa_verified")}</p>}
      </section>
      <section aria-label={t("ui.local_preferences")} className="space-y-2">
        <p className="text-sm text-muted-foreground">{t("ui.local_preferences")}</p>
        <PreferenceControls />
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">{t("ui.pending")}</h2>
        <ul className="grid gap-3 sm:grid-cols-2">
          {spec.items.map(item => <li key={item} className="rounded-lg border bg-card p-4">
            <h3 className="font-medium">{t(item)}</h3>
            <p className="text-sm text-muted-foreground">{t("ui.not_ready")}</p>
          </li>)}
        </ul>
      </section>
    </main>
  )
}
