"use client"

import { Suspense, useEffect, useState } from "react"
import { useAuth } from "@/lib/context/AuthProvider"
import { useLanguage, useLocale } from "@/lib/context/LanguageProvider"
import { useTheme } from "@/lib/context/ThemeProvider"
import { getTranslation, TranslationKey } from "@/lib/i18n/translations"
import { useSearchParams } from "next/navigation"
import { replaceSessionPage } from "@/lib/context/session-navigation"
import { useCallback } from "react"
import { SessionExit } from "@/lib/context/SessionExit"
import { PreferenceControls } from "@/lib/context/PreferenceControls"

type Role = "STUDENT" | "TEACHER" | "ADMIN"

const roleOptions: { value: Role; labelKey: TranslationKey }[] = [
  { value: "STUDENT", labelKey: "role.student" },
  { value: "TEACHER", labelKey: "role.teacher" },
  { value: "ADMIN", labelKey: "role.admin" },
]

function LoginForm() {
  const { signIn, loading: authLoading, error: authError } = useAuth()
  const { direction } = useLanguage()
  const { resolvedTheme } = useTheme()
  const searchParams = useSearchParams()
  const localeHook = useLocale()

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const roleParam = searchParams.get("role")
  const [selectedRole, setSelectedRole] = useState<Role>(roleParam === "ADMIN" || roleParam === "TEACHER" ? roleParam : "STUDENT")
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showPassword, setShowPassword] = useState(false)


  const t = useCallback(
    (key: TranslationKey) => getTranslation(localeHook, key),
    [localeHook]
  )

  useEffect(() => {
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) {
        setEmail(""); setPassword(""); setIsLoading(false); setError(null); setShowPassword(false)
      }
    }
    window.addEventListener("pageshow", onPageShow)
    return () => window.removeEventListener("pageshow", onPageShow)
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setIsLoading(true)

    try {
      const result = await signIn(email, password, selectedRole)

      if (result.error) {
        // Map Supabase errors to user-friendly messages
        if (result.error === "LOGIN_ROLE_MISMATCH" || result.error === "LOGIN_SESSION_CLEANUP_FAILED") {
          setError(result.error)
          setPassword(""); setShowPassword(false)
        } else if (/invalid.*(?:credentials|password|email|phone)|(?:email|phone).*(?:invalid|incorrect)|invalid_grant|\bphone\b/i.test(result.error)) {
          setError(t("auth.invalid_credentials"))
        } else if (result.error.includes("Email not confirmed")) {
          setError(t("auth.invalid_credentials"))
        } else {
          setError(t("auth.network_error"))
        }
        setIsLoading(false)
        return
      }

      // Fixed internal destination; the server chooses the actual role.
      setEmail(""); setPassword(""); setShowPassword(false)
      replaceSessionPage("/")
    } catch (err) {
      console.error("Sign in error:", err)
      setError(t("auth.network_error"))
    } finally {
      setIsLoading(false)
    }
  }

  const handleRoleChange = (role: Role) => {
    setSelectedRole(role)
    setError(null)
    // Update URL without navigation
    const params = new URLSearchParams()
    params.set("role", role)
    window.history.replaceState(null, "", `/login?${params.toString()}`)
  }

  const rawError = error || authError
  const displayError = rawError === "LOGIN_ROLE_MISMATCH"
    ? (localeHook === "ar" ? "هذا الحساب لا يطابق مساحة الدخول المحددة. اختر المساحة المناسبة." : localeHook === "en" ? "This account does not match the selected portal. Choose the correct portal." : "Ce compte ne correspond pas à l’espace sélectionné. Choisissez le bon espace.")
    : rawError === "LOGIN_SESSION_CLEANUP_FAILED"
      ? (localeHook === "ar" ? "تم رفض الدخول، ولكن تعذر تأكيد إنهاء الجلسة. أعد المحاولة." : localeHook === "en" ? "Access denied; session termination could not be confirmed. Try again." : "Accès refusé ; la fermeture de la session n’a pas pu être confirmée. Réessayez.")
      : rawError && /phone|téléphone|invalid_grant|invalid login credentials/i.test(rawError) ? t("auth.invalid_credentials") : rawError

  return (
    <main className="eq-login" dir={direction} data-theme={resolvedTheme}>
      <aside className="eq-brand">
        <div className="eq-brand-header">
          <img
            src="/logo_emines_blanc_transparent.png" decoding="sync" fetchPriority="high"
            alt="EMINES - UM6P"
            className="eq-brand-emblem"
          />
          <div className="eq-brand-divider" aria-hidden="true" />
          <h1 className="eq-brand-logo">E-QUIZ</h1>
          <p>{localeHook === "ar" ? "منصة التقييم الذكي" : localeHook === "en" ? "Intelligent Assessment Platform" : "Plateforme d’Évaluation Intelligente"}</p>
        </div>
        <p className="eq-brand-bottom">{localeHook === "ar" ? "تقييم قائم حصرياً على الدروس المودعة." : localeHook === "en" ? "Assessment based exclusively on uploaded course content." : "Évaluation formative et sommative générée exclusivement à partir des cours déposés."}</p>
      </aside>
      <section className="eq-auth-main">
        <div className="eq-auth-card">
          <header className="eq-auth-title">
            <h2>{t("auth.sign_in")}</h2>
            <p>{localeHook === "ar" ? "اختر مسارك للوصول إلى المنصة" : localeHook === "en" ? "Choose your portal to access the platform" : "Sélectionnez votre espace d’accès"}</p>
          </header>
          <div className="eq-tabs" role="tablist" aria-label={t("ui.role_select")}>
            {roleOptions.map(role => <button type="button" key={role.value} role="tab" disabled={isLoading || authLoading} aria-selected={selectedRole === role.value} onClick={() => handleRoleChange(role.value)} className="eq-tab">{t(role.labelKey)}</button>)}
          </div>
          <div className="eq-controls"><PreferenceControls /></div>

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* Error Message */}
          {displayError && (
            <div
              className="p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm"
              role="alert"
            >
              {displayError}
            </div>
          )}

          {/* Email Field */}
          <div>
            <label
              htmlFor="email"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
            >
              {t("auth.email")}
            </label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={isLoading || authLoading}
              className="w-full px-4 py-2.5 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              placeholder={t("auth.email")}
              aria-describedby="email-hint"
            />
            <span id="email-hint" className="sr-only">
              {t("auth.email")}
            </span>
          </div>

          {/* Password Field */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label
                htmlFor="password"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300"
              >
                {t("auth.password")}
              </label>
            </div>
            <div className="relative">
              <input
                id="password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={isLoading || authLoading}
                className="w-full px-4 py-2.5 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-colors disabled:opacity-50 disabled:cursor-not-allowed pe-12"
                placeholder={t("auth.password")}
                aria-describedby="password-hint"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute end-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded"
                aria-label={t(showPassword ? "ui.hide_password" : "ui.show_password")}
                aria-pressed={showPassword}
              >
                {showPassword ? (
                  <svg
                    className="w-5 h-5"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"
                    />
                  </svg>
                ) : (
                  <svg
                    className="w-5 h-5"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
                    />
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
                    />
                  </svg>
                )}
              </button>
            </div>
            <span id="password-hint" className="sr-only">
              {t("auth.password")}
            </span>
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={isLoading || authLoading}
            className="eq-submit disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {isLoading || authLoading ? (
              <>
                <svg
                  className="animate-spin h-5 w-5"
                  xmlns="http://www.w3.org/2000/svg"
                  fill="none"
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
                {t("auth.signing_in")}
              </>
            ) : (
              t("auth.secure_sign_in")
            )}
          </button>
        </form>

        {/* Footer */}
        <div className="mt-6 text-center text-sm text-gray-600 dark:text-gray-400">
          <p>{t("ui.login_footer")}</p>
        </div>
        </div>
      </section>
    </main>
  )
}

export default function LoginPage() {
  return <Suspense fallback={<SessionExit exiting={false} />}><LoginForm /></Suspense>
}
