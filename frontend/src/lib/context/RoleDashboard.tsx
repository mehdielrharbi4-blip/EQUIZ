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

type Section = "dashboard" | "users" | "promotions" | "modules" | "chapters" | "documents"
const destinations: Partial<Record<TranslationKey, Section>> = {
  "ui.admin_users": "users",
  "ui.admin_promotions": "promotions",
  "ui.admin_modules": "modules",
  "ui.teacher_modules": "modules",
  "ui.teacher_chapters": "chapters",
  "ui.teacher_documents": "documents",
  "ui.student_courses": "modules",
}

const descriptions = {
 fr: {dashboard:"Vue générale",users:"Gérer les comptes étudiants et professeurs.",promotions:"Organiser les promotions et les affectations.",modules:"Consulter et organiser les modules autorisés.",chapters:"Accéder aux chapitres par module.",documents:"Consulter les supports par module et chapitre."},
 en: {dashboard:"Overview",users:"Manage student and teacher accounts.",promotions:"Organize cohorts and assignments.",modules:"View and organize authorized modules.",chapters:"Access chapters by module.",documents:"Access course materials by module and chapter."},
 ar: {dashboard:"نظرة عامة",users:"إدارة حسابات الطلاب والأساتذة.",promotions:"تنظيم الأفواج والتعيينات.",modules:"عرض وتنظيم الوحدات المسموحة.",chapters:"الوصول إلى الفصول حسب الوحدة.",documents:"الوصول إلى الوثائق حسب الوحدة والفصل."},
} as const

type Role = "ADMIN" | "TEACHER" | "STUDENT"
const roleDescriptions = {
 fr: {ADMIN:{modules:"Consulter et retirer les modules du catalogue."}, TEACHER:{modules:"Créer et configurer vos modules.",chapters:"Créer et supprimer les chapitres de vos modules.",documents:"Déposer, consulter, télécharger et retirer vos supports."}, STUDENT:{modules:"Consulter les modules de votre promotion.",chapters:"Consulter les chapitres autorisés.",documents:"Consulter et télécharger les supports autorisés."}},
 en: {ADMIN:{modules:"View and remove modules from the catalog."}, TEACHER:{modules:"Create and configure your modules.",chapters:"Create and remove chapters in your modules.",documents:"Upload, view, download and remove your materials."}, STUDENT:{modules:"View modules in your cohort.",chapters:"View authorized chapters.",documents:"View and download authorized materials."}},
 ar: {ADMIN:{modules:"عرض الوحدات وإزالتها من الفهرس."}, TEACHER:{modules:"إنشاء وحداتك وتهيئتها.",chapters:"إنشاء فصول وحداتك وحذفها.",documents:"رفع وثائقك وعرضها وتنزيلها وإزالتها."}, STUDENT:{modules:"عرض وحدات فوجك.",chapters:"عرض الفصول المسموحة.",documents:"عرض الوثائق المسموحة وتنزيلها."}},
} satisfies Record<"fr"|"en"|"ar", Record<Role, Partial<Record<Section,string>>>>
const content: Record<Role, { title: TranslationKey; label: TranslationKey; items: TranslationKey[] }> = {
  ADMIN: { title: "ui.admin_title", label: "role.admin", items: [
    "ui.admin_users", "ui.admin_promotions", "ui.admin_modules",
  ] },
  TEACHER: { title: "ui.teacher_title", label: "role.teacher", items: [
    "ui.teacher_modules", "ui.teacher_chapters", "ui.teacher_documents",
  ] },
  STUDENT: { title: "ui.student_title", label: "role.student", items: [
    "ui.student_courses", "ui.teacher_chapters", "ui.teacher_documents",
  ] },
}

// Presentation only. The enclosing server page and Django enforce access.
export function RoleDashboard({ role }: { role: Role }) {
  const { user, loading } = useAuth()
  const [section, setSection] = useState<Section>("dashboard")
  const [moduleId, setModuleId] = useState<string | undefined>(undefined)
  const { t, direction, locale } = useLanguage()
  function navigate(next: Section, id?: string) { setModuleId(id); setSection(next) }
  if (loading) return <SessionLoading />
  if (!user || user.role !== role) {
    return <p role="alert">{t("ui.session_changed")}</p>
  }
  const spec = content[role]
  const specialized: Partial<Record<Section,string>> = roleDescriptions[locale][role]
  return (
    <main dir={direction} className="eq-shell">
      <aside className="eq-sidebar">
        <button type="button" className="eq-sidebar-head eq-home-logo" onClick={() => navigate("dashboard")}>E-QUIZ</button>
        <nav className="eq-nav" aria-label={t("nav.dashboard")}>
          <button type="button" className="eq-nav-item text-start" aria-current={section === "dashboard" ? "page" : undefined} onClick={() => navigate("dashboard")}>{t("nav.dashboard")}</button>
          {spec.items.map(item => {
            const destination = destinations[item]
            return destination ? <button type="button" key={item} className="eq-nav-item text-start" aria-current={section === destination ? "page" : undefined} onClick={() => navigate(destination)}>{t(item)}</button> : null
          })}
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
            <button type="button" className="eq-user-secondary" onClick={() => navigate("dashboard")}>{t("nav.dashboard")}</button>
            {user.session?.access_token ? <AdminUsers key={user.session.access_token} token={user.session.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : role === "ADMIN" && section === "promotions" ? (<>
            <button type="button" className="eq-user-secondary" onClick={() => navigate("dashboard")}>{t("nav.dashboard")}</button>
            {user.session?.access_token ? <AdminPromotions key={user.session.access_token} token={user.session.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : (section === "modules" || section === "chapters" || section === "documents") ? (user.session?.access_token ? <ModuleWorkspace key={`${user.id}:${user.session.access_token}:${section}`} role={role} token={user.session.access_token} mode={section} initialModuleId={moduleId} onOpenSection={navigate} /> : <p role="alert">{t("ui.session_changed")}</p>) : <section className="space-y-3">
            <h2 className="text-lg font-semibold">{{fr:"Vue d’ensemble",en:"Overview",ar:"نظرة عامة"}[locale]}</h2>
            <ul className="eq-feature-grid">
              {spec.items.map(item => {
                const destination = destinations[item]
                return <li key={item} className="eq-feature">
                  <h3>{t(item)}</h3><p className="eq-muted">{destination ? (specialized[destination] ?? descriptions[locale][destination]) : ""}</p>{destination ? <button type="button" className="eq-user-primary" onClick={() => navigate(destination)}>{t(item)}</button> : null}
                </li>
              })}
            </ul>
          </section>}
        </div>
      </div>
    </main>
  )
}
