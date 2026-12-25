"use client"
import {NotificationBell} from "./NotificationBell"

import { StatisticsPanel, ReportsPanel } from "./StatisticsReports"
import { useEffect, useState } from "react"
import Image from "next/image"
import { LogoutForm } from "./LogoutForm"
import { SessionLoading } from "./SessionLoading"
import { AdminUsers } from "./AdminUsers"
import { AdminPromotions } from "./AdminPromotions"
import { QuizHistory } from "./QuizAttempts"
import { StudentQuiz } from "./StudentQuiz"
import { AssignmentsPanel } from "./AssignmentsPanel"
import { ChoiceIcon } from "./QuizChoice"
import { ModuleWorkspace } from "./ModuleWorkspace"
import { RecentDocuments } from "./RecentDocuments"
import { EqModal } from "./EqModal"
import { useAuth } from "./AuthProvider"
import { useLanguage } from "./LanguageProvider"
import { ProfileBar } from "./ProfileBar"
import { PreferenceControls } from "./PreferenceControls"
import type { TranslationKey } from "@/lib/i18n/translations"

type Section = "dashboard" | "users" | "promotions" | "modules" | "chapters" | "documents" | "history" | "statistics" | "reports" | "assignments" | "quizHome" | "training"
const destinations: Partial<Record<TranslationKey, Exclude<Section, "training">>> = {
  "ui.statistics": "statistics",
  "ui.reports": "reports",
  "ui.admin_users": "users",
  "ui.admin_promotions": "promotions",
  "ui.admin_modules": "modules",
  "ui.teacher_modules": "modules",
  "ui.teacher_chapters": "chapters",
  "ui.teacher_documents": "documents",
  "ui.student_courses": "modules",
  "ui.student_configure_quiz": "quizHome",
  "ui.student_history": "history",
}

// Old links and saved navigation may still use the former practice section name.
const knownSection = (value: string | null) => (value === "quiz" ? "training" : value) as Section | null

const descriptions = {
 fr: {statistics:"Suivre les résultats des quiz.",reports:"Consulter ou transmettre les signalements.",history:"Consulter les résultats et les corrections des quiz.",quizHome:"Retrouver vos devoirs et votre historique.",dashboard:"Vue générale",users:"Gérer les comptes étudiants et professeurs.",promotions:"Organiser les promotions et les affectations.",modules:"Consulter et organiser les modules autorisés.",chapters:"Accéder aux chapitres par module.",documents:"Consulter les supports par module et chapitre."},
 en: {statistics:"Track quiz results.",reports:"View or submit reports.",history:"Review quiz results and corrections.",quizHome:"Find your assignments and history.",dashboard:"Overview",users:"Manage student and teacher accounts.",promotions:"Organize cohorts and assignments.",modules:"View and organize authorized modules.",chapters:"Access chapters by module.",documents:"Access course materials by module and chapter."},
 ar: {statistics:"Ù…ØªØ§Ø¨Ø¹Ø© Ù†ØªØ§Ø¦Ø¬ Ø§Ù„Ø§Ø®ØªØ¨Ø§Ø±Ø§Øª.",reports:"Ø¹Ø±Ø¶ Ø§Ù„Ø¨Ù„Ø§ØºØ§Øª Ø£Ùˆ Ø¥Ø±Ø³Ø§Ù„Ù‡Ø§.",history:"Ø¹Ø±Ø¶ Ù†ØªØ§Ø¦Ø¬ Ø§Ù„Ø§Ø®ØªØ¨Ø§Ø±Ø§Øª ÙˆØªØµØ­ÙŠØ­Ø§ØªÙ‡Ø§.",quizHome:"الاطلاع على الواجبات والسجل.",dashboard:"Ù†Ø¸Ø±Ø© Ø¹Ø§Ù…Ø©",users:"Ø¥Ø¯Ø§Ø±Ø© Ø­Ø³Ø§Ø¨Ø§Øª Ø§Ù„Ø·Ù„Ø§Ø¨ ÙˆØ§Ù„Ø£Ø³Ø§ØªØ°Ø©.",promotions:"ØªÙ†Ø¸ÙŠÙ… Ø§Ù„Ø£ÙÙˆØ§Ø¬ ÙˆØ§Ù„ØªØ¹ÙŠÙŠÙ†Ø§Øª.",modules:"Ø¹Ø±Ø¶ ÙˆØªÙ†Ø¸ÙŠÙ… Ø§Ù„ÙˆØ­Ø¯Ø§Øª Ø§Ù„Ù…Ø³Ù…ÙˆØ­Ø©.",chapters:"Ø§Ù„ÙˆØµÙˆÙ„ Ø¥Ù„Ù‰ Ø§Ù„ÙØµÙˆÙ„ Ø­Ø³Ø¨ Ø§Ù„ÙˆØ­Ø¯Ø©.",documents:"Ø§Ù„ÙˆØµÙˆÙ„ Ø¥Ù„Ù‰ Ø§Ù„ÙˆØ«Ø§Ø¦Ù‚ Ø­Ø³Ø¨ Ø§Ù„ÙˆØ­Ø¯Ø© ÙˆØ§Ù„ÙØµÙ„."},
} as const

type Role = "ADMIN" | "TEACHER" | "STUDENT"
const roleDescriptions = {
 fr: {ADMIN:{modules:"Consulter et retirer les modules du catalogue."}, TEACHER:{modules:"Créer et configurer vos modules.",chapters:"Créer et supprimer les chapitres de vos modules.",documents:"Déposer, consulter, télécharger et retirer vos supports."}, STUDENT:{modules:"Retrouver vos chapitres et les supports de vos modules.",chapters:"Consulter les chapitres autorisés.",documents:"Consulter et télécharger les supports autorisés."}},
 en: {ADMIN:{modules:"View and remove modules from the catalog."}, TEACHER:{modules:"Create and configure your modules.",chapters:"Create and remove chapters in your modules.",documents:"Upload, view, download and remove your materials."}, STUDENT:{modules:"Find chapters and materials in your modules.",chapters:"View authorized chapters.",documents:"View and download authorized materials."}},
 ar: {ADMIN:{modules:"Ø¹Ø±Ø¶ Ø§Ù„ÙˆØ­Ø¯Ø§Øª ÙˆØ¥Ø²Ø§Ù„ØªÙ‡Ø§ Ù…Ù† Ø§Ù„ÙÙ‡Ø±Ø³."}, TEACHER:{modules:"Ø¥Ù†Ø´Ø§Ø¡ ÙˆØ­Ø¯Ø§ØªÙƒ ÙˆØªÙ‡ÙŠØ¦ØªÙ‡Ø§.",chapters:"Ø¥Ù†Ø´Ø§Ø¡ ÙØµÙˆÙ„ ÙˆØ­Ø¯Ø§ØªÙƒ ÙˆØ­Ø°ÙÙ‡Ø§.",documents:"Ø±ÙØ¹ ÙˆØ«Ø§Ø¦Ù‚Ùƒ ÙˆØ¹Ø±Ø¶Ù‡Ø§ ÙˆØªÙ†Ø²ÙŠÙ„Ù‡Ø§ ÙˆØ¥Ø²Ø§Ù„ØªÙ‡Ø§."}, STUDENT:{modules:"Ø§Ù„ÙˆØµÙˆÙ„ Ø¥Ù„Ù‰ ÙØµÙˆÙ„ ÙˆÙˆØ«Ø§Ø¦Ù‚ ÙˆØ­Ø¯Ø§ØªÙƒ.",chapters:"Ø¹Ø±Ø¶ Ø§Ù„ÙØµÙˆÙ„ Ø§Ù„Ù…Ø³Ù…ÙˆØ­Ø©.",documents:"Ø¹Ø±Ø¶ Ø§Ù„ÙˆØ«Ø§Ø¦Ù‚ Ø§Ù„Ù…Ø³Ù…ÙˆØ­Ø© ÙˆØªÙ†Ø²ÙŠÙ„Ù‡Ø§."}},
} satisfies Record<"fr"|"en"|"ar", Record<Role, Partial<Record<Section,string>>>>
const content: Record<Role, { items: TranslationKey[] }> = {
  ADMIN: { items: [
    "ui.admin_users", "ui.admin_promotions", "ui.admin_modules", "ui.reports",
  ] },
  TEACHER: { items: [
    "ui.teacher_modules", "ui.statistics", "ui.reports",
  ] },
  STUDENT: { items: [
    "ui.student_courses", "ui.student_configure_quiz", "ui.statistics", "ui.reports",
  ] },
}

// Dashboard actions are intentionally separate from the sidebar labels.
const dashboardActions = {
  fr: {statistics:"Voir les statistiques",reports:"Ouvrir les signalements",users:"Gérer les comptes", promotions:"Gérer les promotions", modules:"Ouvrir les modules", chapters:"Voir les chapitres", documents:"Ouvrir les documents", quizHome:"Ouvrir les quiz",history:"Ouvrir l’historique"},
  en: {statistics:"View statistics",reports:"Open reports",users:"Manage accounts", promotions:"Manage cohorts", modules:"Open modules", chapters:"View chapters", documents:"Open documents", quizHome:"Open quizzes",history:"Open history"},
  ar: {statistics:"Ø¹Ø±Ø¶ Ø§Ù„Ø¥Ø­ØµØ§Ø¦ÙŠØ§Øª",reports:"ÙØªØ­ Ø§Ù„Ø¨Ù„Ø§ØºØ§Øª",users:"Ø¥Ø¯Ø§Ø±Ø© Ø§Ù„Ø­Ø³Ø§Ø¨Ø§Øª", promotions:"Ø¥Ø¯Ø§Ø±Ø© Ø§Ù„Ø£ÙÙˆØ§Ø¬", modules:"ÙØªØ­ Ø§Ù„ÙˆØ­Ø¯Ø§Øª", chapters:"Ø¹Ø±Ø¶ Ø§Ù„ÙØµÙˆÙ„", documents:"ÙØªØ­ Ø§Ù„ÙˆØ«Ø§Ø¦Ù‚", quizHome:"فتح الاختبارات",history:"ÙØªØ­ Ø§Ù„Ø³Ø¬Ù„"},
} satisfies Record<"fr" | "en" | "ar", Record<Exclude<Section, "dashboard" | "assignments" | "training">, string>>

const dashboardIcons: Record<Section, string> = {
  training: "M12 2l2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z",
  quizHome: "M9 3H5v19h14V3h-4 M9 2h6v5H9z M8 12l2 2 5-5 M8 18h8",
  assignments: "M9 3H5v19h14V3h-4 M9 2h6v5H9z",
  dashboard: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  statistics: "M3 3v18h18 M7 16l4-5 4 2 5-8",
  reports: "M4 22V3h15l-3 5 3 5H4",
  users: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75",
  promotions: "M2 10l10-5 10 5-10 5z M6 12v5c3 3 9 3 12 0v-5 M22 10v7",
  modules: "M12 7v14 M3 4h4a5 5 0 0 1 5 5 5 5 0 0 1 5-5h4v15h-4a5 5 0 0 0-5 2 5 5 0 0 0-5-2H3z",
  chapters: "M3 7h7l2 3h9v10H3z M3 7V4h7l2 3h9v3",
  documents: "M6 2h8l5 5v15H6z M14 2v6h5 M9 13h7 M9 17h7",
  history: "M3 12a9 9 0 1 1 3 6.7 M3 5v7h7 M12 7v5l4 2",
}

function NavIcon({section}:{section:Section}) {
  return <svg className="eq-nav-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={dashboardIcons[section]}/></svg>
}

// Presentation only. The enclosing server page and Django enforce access.
export function RoleDashboard({ role, initialSection = "dashboard" }: { role: Role; initialSection?: Section }) {
  const { user, loading } = useAuth()
  const [section, setSection] = useState<Section>(initialSection)
  const [navReady, setNavReady] = useState(false)
  const [reportInbox,setReportInbox]=useState(false)
  const [moduleId, setModuleId] = useState<string | undefined>(undefined)
  const [chapterId,setChapterId]=useState<string|undefined>(undefined)
  const { t, direction, locale } = useLanguage()
  useEffect(() => {
    if (typeof window === "undefined") return
    const key = `equiz:nav:${role}`
    const params = new URLSearchParams(window.location.search)
    const savedRaw = window.localStorage.getItem(key)
    const saved = savedRaw ? (JSON.parse(savedRaw) as { section?: Section; moduleId?: string; chapterId?: string }) : null
    const nextSection = knownSection(params.get("section")) ?? initialSection
    const nextModule = params.get("module") ?? saved?.moduleId
    const nextChapter = params.get("chapter") ?? saved?.chapterId
    if (nextSection) setSection(nextSection)
    if (nextModule) setModuleId(nextModule)
    if (nextChapter) setChapterId(nextChapter)
    setNavReady(true)

    const onPopState = () => {
      const p = new URLSearchParams(window.location.search)
      setSection(knownSection(p.get("section")) ?? initialSection)
      setModuleId(p.get("module") ?? undefined)
      setChapterId(p.get("chapter") ?? undefined)
    }
    window.addEventListener("popstate", onPopState)

return () => window.removeEventListener("popstate", onPopState)
  }, [role, initialSection])

function navigate(next: Section, id?: string, chapter?: string) {
    setModuleId(id)
    setChapterId(chapter)
    setSection(next)
    if (typeof window !== "undefined") {
      window.localStorage.setItem(`equiz:nav:${role}`, JSON.stringify({ section: next, moduleId: id, chapterId: chapter }))
      const url = new URL(window.location.href)
      url.searchParams.set("section", String(next))
      if (id) url.searchParams.set("module", id); else url.searchParams.delete("module")
      if (chapter) url.searchParams.set("chapter", chapter); else url.searchParams.delete("chapter")
      window.history.pushState({ section: next, moduleId: id, chapterId: chapter }, "", url.toString())
    }
    document.documentElement.scrollTop = 0
    document.body.scrollTop = 0
  }
  const quizOpen=role==="STUDENT"&&["quizHome","training","assignments","history"].includes(section)
  if (loading || !navReady) return <SessionLoading />
  if (!user || user.role !== role) {
    return <p role="alert">{t("ui.session_changed")}</p>
  }
  const spec = content[role]
  const specialized: Partial<Record<Section,string>> = roleDescriptions[locale][role]
  return (
    <main dir={direction} className="eq-shell">
      <aside className="eq-sidebar">
        <button type="button" className="eq-sidebar-head eq-home-logo" aria-label="E-QUIZ" onClick={() => navigate("dashboard")}><Image src="/emines-logo.png" alt="EMINES" width={360} height={300} priority unoptimized /><span>E-QUIZ</span></button>
        <nav className="eq-nav" aria-label={t("nav.dashboard")}>
          <button type="button" className="eq-nav-item text-start" aria-current={section === "dashboard" ? "page" : undefined} onClick={() => navigate("dashboard")}><NavIcon section="dashboard"/>{t("nav.dashboard")}</button>
          {spec.items.map(item => {
            const destination = destinations[item]
            if(destination==="quizHome"&&role==="STUDENT")return <div key={item} className="eq-nav-group"><button type="button" className="eq-nav-item text-start" aria-expanded={quizOpen} aria-current={quizOpen?"page":undefined} onClick={()=>navigate("quizHome")}><NavIcon section="quizHome"/>Quiz <span className="eq-nav-chevron" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={quizOpen?"m6 9 6 6 6-6":"m9 6 6 6-6 6"}/></svg></span></button>{quizOpen&&<div className="eq-subnav"><button type="button" aria-current={section==="training"?"page":undefined} onClick={()=>navigate("training")}>S’entraîner</button><button type="button" aria-current={section==="assignments"?"page":undefined} onClick={()=>navigate("assignments")}>Mes devoirs</button><button type="button" aria-current={section==="history"?"page":undefined} onClick={()=>navigate("history")}>Historique</button></div>}</div>
            const itemButton = destination ? <button type="button" key={item} className="eq-nav-item text-start" aria-current={section === destination || (destination === "modules" && (section === "chapters"||section==="documents")) ? "page" : undefined} onClick={() => navigate(destination)}><NavIcon section={destination}/>{t(item)}</button> : null
            if(role==="TEACHER"&&destination==="modules")return [itemButton,<button key="teacher-assignments" type="button" className="eq-nav-item text-start" aria-current={section==="assignments"?"page":undefined} onClick={()=>navigate("assignments")}><NavIcon section="assignments"/>Quiz · Devoirs</button>]
            return itemButton
          })}

        </nav>
        <div className="eq-sidebar-profile">
          <div className="eq-profile-cluster"><ProfileBar key={`${user.id}:${user?.session?.access_token ?? ""}`} user={user} token={user?.session?.access_token} /></div>
            <LogoutForm className="eq-global-logout" iconOnly />
        </div>
      </aside>
      <div className="eq-main">
        <header className="eq-topbar">
          <div className="eq-global-actions">
            {user?.session?.access_token&&<NotificationBell key={user.id} owner={user.id} token={user?.session?.access_token} onNavigate={(next,id,meta)=>{setReportInbox(id.startsWith("course-report:"));if(typeof window!=="undefined"&&meta){const params=new URLSearchParams(window.location.search);if(meta.module_id)params.set("module",meta.module_id);if(meta.chapter_id)params.set("chapter",meta.chapter_id);if(meta.document_id)params.set("doc",meta.document_id);if(meta.assignment_id)params.set("assignment",meta.assignment_id);const qs=params.toString();if(qs)window.history.replaceState(null,"",`${window.location.pathname}?${qs}`)}const target=next==="modules"&&meta?.module_id&&meta?.chapter_id?"documents":next;navigate(target,meta?.module_id,meta?.chapter_id)}}/>}
            <section aria-label={t("ui.local_preferences")}><PreferenceControls iconOnly /></section>
          </div>
        </header>
        <div key={section} className="eq-content space-y-6 eq-page-transition" data-section={section} data-role={role}>
          {role==="STUDENT"&&(section==="training"||section==="assignments"||section==="history")&&<nav className="eq-breadcrumb eq-quiz-crumb" aria-label={ {fr:"Navigation Quiz",en:"Quiz navigation",ar:"ØªÙ†Ù‚Ù„ Ø§Ù„Ø§Ø®ØªØ¨Ø§Ø±Ø§Øª"}[locale]}><button type="button" onClick={()=>navigate("quizHome")}>Quiz</button><span aria-hidden="true">/</span><span aria-current="page">{(section==="training"?{fr:"S’entraîner",en:"Practice",ar:"تدرّب"}:section==="assignments"?{fr:"Mes devoirs",en:"My assignments",ar:"ÙˆØ§Ø¬Ø¨Ø§ØªÙŠ"}:{fr:"Historique",en:"History",ar:"Ø§Ù„Ø³Ø¬Ù„"})[locale]}</span></nav>}
          {role==="STUDENT"&&section==="quizHome"?<section className="eq-quiz-hub"><header className="eqx-hub-head"><h2 className="eq-page-title">À vous de jouer.</h2><p>Entraînez-vous librement, rendez vos devoirs et suivez vos résultats.</p></header><div className="eq-hub-grid"><button type="button" className="eq-hub-card eq-hub-training" onClick={()=>navigate("training")}><span className="eq-hub-icon"><ChoiceIcon name="training"/></span><h3>S’entraîner</h3><p>Choisissez un module, des chapitres et une difficulté : l’IA génère votre quiz.</p><span className="eq-hub-action">Configurer un quiz <ChoiceIcon name="arrow"/></span></button><button type="button" className="eq-hub-card" onClick={()=>navigate("assignments")}><span className="eq-hub-icon"><ChoiceIcon name="assignment"/></span><h3>Mes devoirs</h3><p>Consultez les quiz publiés par vos professeurs et remettez vos réponses avant l’échéance.</p><span className="eq-hub-action">Ouvrir mes devoirs <ChoiceIcon name="arrow"/></span></button><button type="button" className="eq-hub-card" onClick={()=>navigate("history")}><span className="eq-hub-icon"><ChoiceIcon name="document"/></span><h3>Historique</h3><p>Consultez les résultats et les corrections de vos quiz passés.</p><span className="eq-hub-action">Voir l’historique <ChoiceIcon name="arrow"/></span></button></div></section>:section === "training" && role === "STUDENT" && user?.session?.access_token ? <StudentQuiz key={user.id} token={user?.session?.access_token}/> : section === "assignments" && role !== "ADMIN" && user?.session?.access_token ? <AssignmentsPanel token={user?.session?.access_token} role={role}/> : section === "statistics" && role !== "ADMIN" && user?.session?.access_token ? <StatisticsPanel token={user?.session?.access_token} role={role}/> : section === "reports" && user?.session?.access_token ? <ReportsPanel token={user?.session?.access_token} role={role} initialReceived={reportInbox}/> : role === "ADMIN" && section === "users" ? (<>
            {user?.session?.access_token ? <AdminUsers key={user?.session?.access_token} token={user?.session?.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : role === "ADMIN" && section === "promotions" ? (<>
            {user?.session?.access_token ? <AdminPromotions key={user?.session?.access_token} token={user?.session?.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>}
          </>) : role === "STUDENT" && section === "history" ? (user?.session?.access_token ? <QuizHistory key={user.id} token={user?.session?.access_token} /> : <p role="alert">{t("ui.session_changed")}</p>) : (section === "modules" || section === "chapters" || section === "documents") ? (user?.session?.access_token ? <ModuleWorkspace key={`${user.id}:${user?.session?.access_token}:${section}:${moduleId??""}:${chapterId??""}`} role={role} token={user?.session?.access_token} mode={section} initialModuleId={moduleId} initialChapterId={chapterId} onOpenSection={navigate} /> : <p role="alert">{t("ui.session_changed")}</p>) : <section className="space-y-3">
            <h1>{t("nav.dashboard")}</h1>
            <ul className="eq-feature-grid">
              {spec.items.map(item => {
                const destination = destinations[item]
                if (!destination || destination === "dashboard" || destination === "assignments") return null
                const title = destination==="quizHome"?"Quiz":t(item)
                const action = destination === "modules" && role === "STUDENT"
                  ? {fr:"Ouvrir les modules",en:"Open modules",ar:"ÙØªØ­ Ø§Ù„ÙˆØ­Ø¯Ø§Øª"}[locale]
                  : dashboardActions[locale][destination]
                return <li key={item} className="eq-feature eq-feature-action">
                  <span className="eq-feature-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" focusable="false"><path d={dashboardIcons[destination]} /></svg>
                  </span>
                  <h3>{title}</h3>
                  <p className="eq-muted">{specialized[destination] ?? descriptions[locale][destination]}</p>
                  <button type="button" className="eq-feature-cta" onClick={() => navigate(destination)}>
                    <span>{action}</span>
                    <svg aria-hidden="true" focusable="false" className="eq-feature-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14m-6-6 6 6-6 6" /></svg>
                  </button>
                </li>
              })}
            </ul>
            {role==="TEACHER"&&user?.session?.access_token&&<div className="eq-recent-block"><RecentDocuments key={user.id} token={user?.session?.access_token} onUploadPdf={() => setSection("documents")} /></div>}
            {role==="STUDENT"&&(
              <section className="eq-revision-banner" aria-label="Espace révision">
                <div className="eq-revision-main">
                  <span className="eq-revision-eyebrow">ESPACE RÉVISION</span>
                  <h2>Entraînez-vous maintenant</h2>
                  <p>Un nouveau quiz pour consolider vos connaissances, à votre rythme.</p>
                  <button type="button" className="eq-revision-cta" onClick={() => navigate("training")}>
                    <span>Commencer un entraînement</span>
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              </section>
            )}
          </section>}
        </div>
      </div>
    </main>
  )
}



