"use client"
import { useLanguage } from "./LanguageProvider"
import { useTheme } from "./ThemeProvider"

// No protected content, credentials, or controls while the session is revoked.
export function SessionExit({exiting=true}:{exiting?:boolean}) {
  const { direction, locale, t } = useLanguage()
  const { resolvedTheme } = useTheme()
  const message = {fr:"Déconnexion sécurisée",en:"Signing out securely",ar:"تسجيل الخروج بأمان"}[locale]
  return <main dir={direction} className="eq-login eq-session-exit" data-theme={resolvedTheme}>
    <aside className="eq-brand"><div><h1 className="eq-brand-logo">E-QUIZ</h1><p>{locale === "ar" ? "منصة التقييم الذكي — EMINES / UM6P" : locale === "en" ? "Intelligent Assessment Platform — EMINES / UM6P" : "Plateforme d’Évaluation Intelligente — EMINES / UM6P"}</p></div><p className="eq-brand-bottom">{locale === "ar" ? "تقييم قائم حصرياً على الدروس المودعة." : locale === "en" ? "Assessment based exclusively on uploaded course content." : "Évaluation formative et sommative générée exclusivement à partir des cours déposés."}</p></aside>
    <section className="eq-auth-main"><div className="eq-auth-card" role="status" aria-live="polite">
      <header className="eq-auth-title"><h2>{t("auth.sign_in")}</h2><p>{exiting?message:t("common.loading")}</p></header>
      <div className="eq-tabs" aria-hidden="true"><span className="eq-tab">{t("role.student")}</span><span className="eq-tab">{t("role.teacher")}</span><span className="eq-tab">{t("role.admin")}</span></div>
      <div className="eq-controls eq-exit-controls" aria-hidden="true"><span/><span/></div>
      <div className="eq-exit-fields" aria-hidden="true"><div><span>{t("auth.email")}</span><div className="eq-exit-input"/></div><div><span>{t("auth.password")}</span><div className="eq-exit-input"/></div></div>
      <div className="eq-exit-submit" aria-hidden="true"><div className="eq-exit-track"><span /></div></div>
      <p className="mt-6 text-center text-sm eq-muted">{t("ui.login_footer")}</p>
    </div></section>
  </main>
}
