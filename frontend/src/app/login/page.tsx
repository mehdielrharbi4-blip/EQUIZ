"use client"

import { Suspense, useState } from "react"
import { useAuth } from "@/lib/context/AuthProvider"
import { useLanguage, useLocale } from "@/lib/context/LanguageProvider"
import { useTheme } from "@/lib/context/ThemeProvider"
import { getTranslation, TranslationKey } from "@/lib/i18n/translations"
import { useRouter, useSearchParams } from "next/navigation"
import { useCallback } from "react"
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
  const router = useRouter()
  const searchParams = useSearchParams()
  const localeHook = useLocale()

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const roleParam = searchParams.get("role")
  const selectedRole: Role = roleParam === "ADMIN" || roleParam === "TEACHER" ? roleParam : "STUDENT"
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showPassword, setShowPassword] = useState(false)


  const t = useCallback(
    (key: TranslationKey) => getTranslation(localeHook, key),
    [localeHook]
  )

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setIsLoading(true)

    try {
      const result = await signIn(email, password)

      if (result.error) {
        // Map Supabase errors to user-friendly messages
        if (result.error.includes("Invalid login credentials")) {
          setError(t("auth.invalid_credentials"))
        } else if (result.error.includes("Email not confirmed")) {
          setError(t("auth.invalid_credentials"))
        } else {
          setError(result.error)
        }
        setIsLoading(false)
        return
      }

      // Fixed internal destination; the server chooses the actual role and MFA route.
      router.push("/")
      router.refresh()
    } catch (err) {
      console.error("Sign in error:", err)
      setError(t("auth.network_error"))
      setIsLoading(false)
    }
  }

  const handleRoleChange = (role: Role) => {
    // Update URL without navigation
    const params = new URLSearchParams()
    params.set("role", role)
    window.history.replaceState(null, "", `/login?${params.toString()}`)
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center p-4"
      dir={direction}
      data-theme={resolvedTheme}
    >
      <div className="w-full max-w-md">
        {/* Logo/Brand */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-gray-100">
            E-QUIZ
          </h1>
          <p className="text-gray-600 dark:text-gray-400 mt-2">
            {t("auth.sign_in")}
          </p>
        </div>

        <div className="mb-6"><PreferenceControls /></div>
        {/* Role Selection Tabs */}
        <div className="mb-6" role="tablist" aria-label={t("ui.role_select")}>
          <div className="flex rounded-lg bg-gray-100 dark:bg-gray-800 p-1">
            {roleOptions.map((role) => (
              <button
                key={role.value}
                role="tab"
                aria-selected={selectedRole === role.value}
                onClick={() => handleRoleChange(role.value)}
                className={`flex-1 py-2 px-4 rounded-md text-sm font-medium transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-gray-900 ${
                  selectedRole === role.value
                    ? "bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 shadow-sm"
                    : "text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100"
                }`}
              >
                {t(role.labelKey)}
              </button>
            ))}
          </div>
        </div>

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* Error Message */}
          {(error || authError) && (
            <div
              className="p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm"
              role="alert"
            >
              {error || authError}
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
              <span className="text-sm text-muted-foreground">{t("auth.forgot_password")} — {t("ui.not_ready")}</span>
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

          {/* Remember Me */}
          <div className="flex items-center">
            <input
              id="remember"
              name="remember"
              type="checkbox"
              className="w-4 h-4 text-blue-600 bg-gray-100 dark:bg-gray-800 border-gray-300 dark:border-gray-600 rounded focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-gray-900"
              disabled
            />
            <label
              htmlFor="remember"
              className="ms-2 text-sm text-gray-600 dark:text-gray-400 cursor-pointer"
            >
              {t("auth.remember_me")} — {t("ui.not_ready")}
            </label>
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={isLoading || authLoading}
            className="w-full py-3 px-4 rounded-lg bg-blue-600 text-white font-medium text-base hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-gray-900 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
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
    </div>
  )
}

export default function LoginPage() {
  return <Suspense fallback={<p role="status">Chargement…</p>}><LoginForm /></Suspense>
}
