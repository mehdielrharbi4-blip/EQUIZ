"use client"

import { useState } from "react"
import { LogoutForm } from "./LogoutForm"
import { SessionLoading } from "./SessionLoading"
import { AdminUsers } from "./AdminUsers"
import { AdminPromotions } from "./AdminPromotions"
import { ModuleWorkspace } from "./ModuleWorkspace"
import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { PreferenceControls } from "./PreferenceControls"
import type { TranslationKey } from "@/lib/i18n/translations"

const moduleItems = ["ui.admin_modules", "ui.teacher_modules", "ui.student_courses"]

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
  const [section, setSection] = useState<"dashboard" | "users" | "promotions" | "modules">("dashboard")
  const { t, direction } = useLanguage()
  if (loading) return <SessionLoading />
  if (!user || user.role !== role) {
    return <p role="alert">{t("ui.session_changed")}</p>
  }
  const spec = content[role]
  return (
    <main dir={direction} className="eq-shell">
      <aside className="eq-sidebar">
        <button type="button" className="eq-sidebar-head eq-home-logo" onClick={() => setSection("dashboard")}>E-QUIZ</button>
        <nav className="eq-nav" aria-label={t("nav.dashboard")}>
          <button type="button" className="eq-nav-item text-start" aria-current={section === "dashboard" ? "page" : undefined} onClick={() => setSection("dashboard")}>{t("nav.dashboard")}</button>
          {spec.items.map(item => item === "ui.admin_users" ? <button type="button" key={item} className="eq-nav-item text-start" aria-current={section === "users" ? "page" : undefined} onClick={() => setSection("users")}>{t(item)}</button> : item === "ui.admin_promotions" ? <button type="button" key={item} className="eq-nav-item text-start" aria-current={section === "promotions" ? "page" : undefined} onClick={() => setSection("promotions")}>{t(item)}</button> : moduleItems.includes(item) ? <button type="button" key={item} className="eq-nav-item text-start" aria-current={section === "modules" ? "page" : undefined} onClick={() => setSection("modules")}>{t(item)}</button> : <span key={item} className="eq-nav-item" aria-disabled="true">{t(item)}</span>)}
        </nav>
      </aside>
      <div className="eq-main">
        <header className="eq-topbar">
          <span>{t(spec.label)}</span>
          <div className="eq-global-actions">
            <section aria-label={t("ui.local_preferences")}><PreferenceControls /></section>
            <LogoutForm className="eq-global-logout" />
          </div>
        </header>
        <div className="eq-content space-y-6">
          <section className="space-y-2">
            <h1>{t(spec.title)}</h1>
            <p>{user.prenom} {user.nom}</p>
          </section>
          {role === "ADMIN" && section === "users" ? (<>
            <button type="button" className="eq-user-secondary" onClick={() => setSection("dashboard")}>{t("nav.dashboard")}</button>
            {user.session?.access_token ? <AdminUsers key={user.session.access_token} token={user.session.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : role === "ADMIN" && section === "promotions" ? (<>
            <button type="button" className="eq-user-secondary" onClick={() => setSection("dashboard")}>{t("nav.dashboard")}</button>
            {user.session?.access_token ? <AdminPromotions key={user.session.access_token} token={user.session.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : section === "modules" ? (user.session?.access_token ? <ModuleWorkspace key={`${user.id}:${user.session.access_token}`} role={role} token={user.session.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>) : <section className="space-y-3">
            <h2 className="text-lg font-semibold">{t("ui.pending")}</h2>
            <ul className="eq-feature-grid">
              {spec.items.map(item => <li key={item} className="eq-feature">
                <h3>{t(item)}</h3>{item === "ui.admin_users" ? <button type="button" className="eq-user-primary" onClick={() => setSection("users")}>{t(item)}</button> : item === "ui.admin_promotions" ? <button type="button" className="eq-user-primary" onClick={() => setSection("promotions")}>{t(item)}</button> : moduleItems.includes(item) ? <button type="button" className="eq-user-primary" onClick={() => setSection("modules")}>{t(item)}</button> : <p className="eq-muted">{t("ui.not_ready")}</p>}
              </li>)}
            </ul>
          </section>}
        </div>
      </div>
    </main>
  )
}
