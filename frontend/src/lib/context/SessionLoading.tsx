"use client"

import { usePathname } from "next/navigation"
import { useLanguage } from "./LanguageProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"

// Dashboard roots keep the application frame (sidebar and top bar) while the session is checked.
const dashboardPaths = new Set(["/student", "/teacher", "/admin"])

const openingLabel = {
  fr: "Ouverture de votre espace",
  en: "Opening your workspace",
  ar: "فتح مساحتك",
}

export function AppShellSkeleton({ label }: { label?: string }) {
  const { locale, direction } = useLanguage()
  return <main dir={direction} className="eq-shell eq-shell-pending" aria-busy="true">
    <aside className="eq-sidebar eq-sidebar-pending" aria-hidden="true">
      <div className="eq-sidebar-head"><span className="eq-pending-brand">E-QUIZ</span></div>
      <div className="eq-nav">
        <span className="eq-skel eq-skel-nav" />
        <span className="eq-skel eq-skel-nav" />
        <span className="eq-skel eq-skel-nav" />
      </div>
    </aside>
    <div className="eq-main">
      <header className="eq-topbar eq-topbar-pending" aria-hidden="true">
        <span className="eq-skel eq-skel-chip" />
      </header>
      <div className="eq-content eq-content-pending">
        <WorkspaceLoading label={label ?? openingLabel[locale]} compact />
      </div>
    </div>
  </main>
}

// Focused pages (configuration, session, history) have no sidebar: keep their top-aligned column.
export function FocusedLoading({ label }: { label?: string }) {
  const { locale, direction } = useLanguage()
  return <main dir={direction} className="eq-content eq-focused-pending w-full max-w-3xl mx-auto" aria-busy="true">
    <span className="eq-skel eq-skel-chip" aria-hidden="true" />
    <WorkspaceLoading label={label ?? openingLabel[locale]} compact />
  </main>
}

export function SessionLoading() {
  const pathname = usePathname()
  const { locale } = useLanguage()
  if (dashboardPaths.has(pathname ?? "")) return <AppShellSkeleton label={openingLabel[locale]} />
  return <FocusedLoading label={openingLabel[locale]} />
}
