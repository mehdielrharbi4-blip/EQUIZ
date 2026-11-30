
"use client"

import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"

import { useAuth } from "@/lib/context/AuthProvider"
import { useLanguage } from "@/lib/context/LanguageProvider"
import { getTranslation } from "@/lib/i18n/translations"
import { createClient } from "@/lib/supabase/client"

type FactorState =
  | {
      token: string
      status: "ready"
      factorIds: string[]
    }
  | {
      token: string
      status: "error"
    }

const messages = {
  fr: {
    loading: "Chargement de l'authentification...",
    factorsLoading: "Chargement des facteurs MFA...",
    noSession: "Connectez-vous pour continuer.",
    forbidden: "Accès non autorisé.",
    notConfigured: "MFA non configuré",
    noFactor: "Aucun facteur TOTP vérifié disponible.",
    factorsError: "Impossible de charger les facteurs MFA.",
    invalidCode: "Le code doit contenir six chiffres.",
    verificationError: "Impossible de vérifier le code MFA.",
    notConfirmed: "Le niveau AAL2 n'a pas été confirmé.",
    verified: "MFA déjà vérifié",
    authenticator: "Application d'authentification",
    login: "Retour à la connexion",
    admin: "Accéder à l'administration",
    home: "Retour à l'accueil",
  },

  en: {
    loading: "Loading authentication...",
    factorsLoading: "Loading MFA factors...",
    noSession: "Sign in to continue.",
    forbidden: "Access denied.",
    notConfigured: "MFA not configured",
    noFactor: "No verified TOTP factor is available.",
    factorsError: "Unable to load MFA factors.",
    invalidCode: "The code must contain six digits.",
    verificationError: "Unable to verify the MFA code.",
    notConfirmed: "AAL2 has not been confirmed.",
    verified: "MFA already verified",
    authenticator: "Authenticator application",
    login: "Return to sign in",
    admin: "Go to administration",
    home: "Return home",
  },

  ar: {
    loading: "جار تحميل المصادقة...",
    factorsLoading: "جار تحميل عوامل المصادقة...",
    noSession: "سجل الدخول للمتابعة.",
    forbidden: "الوصول غير مسموح.",
    notConfigured: "المصادقة الثنائية غير مهيأة",
    noFactor: "لا يوجد عامل مصادقة TOTP موثق.",
    factorsError: "تعذر تحميل عوامل المصادقة.",
    invalidCode: "يجب أن يتكون الرمز من ستة أرقام.",
    verificationError: "تعذر التحقق من رمز المصادقة.",
    notConfirmed: "لم يتم تأكيد مستوى AAL2.",
    verified: "تم التحقق من المصادقة الثنائية",
    authenticator: "تطبيق المصادقة",
    login: "العودة إلى تسجيل الدخول",
    admin: "الانتقال إلى الإدارة",
    home: "العودة إلى الرئيسية",
  },
}

export default function MFAPage() {
  const {
    user,
    session,
    loading: authLoading,
    refreshUser,
  } = useAuth()

  const { locale, direction } = useLanguage()

  const router = useRouter()

  const [supabase] = useState(createClient)

  const [code, setCode] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [factorState, setFactorState] =
    useState<FactorState | null>(null)

  const text = messages[locale]

  const accessToken = session?.access_token
  const role = user?.role
  const aal = user?.aal

  const currentFactors =
    factorState?.token === accessToken
      ? factorState
      : null

  // Load only verified TOTP factors.
  useEffect(() => {
    if (!accessToken || role !== "ADMIN" || aal !== "aal1") {
      return
    }

    let cancelled = false

    async function loadFactors(token: string) {
      try {
        const { data, error } =
          await supabase.auth.mfa.listFactors()

        if (error || !data) {
          if (!cancelled) {
            setFactorState({
              token,
              status: "error",
            })
          }

          return
        }

        const factorIds = data.all
          .filter(
            (factor) =>
              factor.status === "verified" &&
              factor.factor_type === "totp"
          )
          .map((factor) => factor.id)

        if (!cancelled) {
          setFactorState({
            token,
            status: "ready",
            factorIds,
          })
        }
      } catch {
        if (!cancelled) {
          setFactorState({
            token,
            status: "error",
          })
        }
      }
    }

    void loadFactors(accessToken)

    return () => {
      cancelled = true
    }
  }, [supabase, accessToken, role, aal])

  async function handleVerify(event: FormEvent) {
    event.preventDefault()

    if (isLoading || authLoading) return

    setError(null)

    if (
      !user ||
      user.role !== "ADMIN" ||
      user.aal !== "aal1" ||
      !accessToken
    ) {
      setError(text.forbidden)
      return
    }

    if (!/^\d{6}$/.test(code)) {
      setError(text.invalidCode)
      return
    }

    const factorId =
      currentFactors?.status === "ready"
        ? currentFactors.factorIds[0]
        : undefined

    if (!factorId) {
      setError(text.noFactor)
      return
    }

    setIsLoading(true)

    try {
      const challenge = await supabase.auth.mfa.challenge({
        factorId,
      })

      if (challenge.error || !challenge.data?.id) {
        setError(text.verificationError)
        return
      }

      const verification = await supabase.auth.mfa.verify({
        factorId,
        challengeId: challenge.data.id,
        code,
      })

      if (verification.error || !verification.data) {
        setError(
          getTranslation(locale, "auth.invalid_credentials")
        )

        return
      }

      // Obtain the updated profile from Django.
      const profile = await refreshUser()

      if (
        !profile ||
        profile.id !== user.id ||
        profile.role !== "ADMIN" ||
        profile.aal !== "aal2"
      ) {
        setError(text.notConfirmed)
        return
      }

      // Fixed internal destination.
      router.push("/admin")
      router.refresh()
    } catch {
      setError(text.verificationError)
    } finally {
      setIsLoading(false)
    }
  }

  const buttonClass =
    "w-full py-3 px-4 rounded-lg bg-blue-600 " +
    "text-white font-medium hover:bg-blue-700 " +
    "disabled:opacity-50 disabled:cursor-not-allowed"

  function statusPage(
    message: string,
    href?: string,
    linkText?: string,
    isError = false
  ) {
    return (
      <main
        dir={direction}
        className="min-h-screen flex items-center justify-center p-4"
      >
        <div className="w-full max-w-md space-y-5 text-center">
          <h1 className="text-3xl font-bold">
            E-QUIZ
          </h1>

          <p role={isError ? "alert" : "status"}>
            {message}
          </p>

          {href && linkText && (
            <Link
              href={href}
              className={`${buttonClass} block`}
            >
              {linkText}
            </Link>
          )}
        </div>
      </main>
    )
  }

  if (authLoading && !user) {
    return statusPage(text.loading)
  }

  if (!user || !accessToken) {
    return statusPage(
      error ?? text.noSession,
      "/login",
      text.login,
      true
    )
  }

  if (user.role !== "ADMIN") {
    return statusPage(
      text.forbidden,
      "/",
      text.home,
      true
    )
  }

  if (user.aal === "aal2") {
    return statusPage(
      text.verified,
      "/admin",
      text.admin
    )
  }

  if (user.aal !== "aal1") {
    return statusPage(
      text.forbidden,
      "/login",
      text.login,
      true
    )
  }

  if (!currentFactors) {
    return statusPage(text.factorsLoading)
  }

  if (currentFactors.status === "error") {
    return statusPage(
      text.factorsError,
      "/login",
      text.login,
      true
    )
  }

  if (currentFactors.factorIds.length === 0) {
    return statusPage(
      `${text.notConfigured}. ${text.noFactor}`,
      "/login",
      text.login,
      true
    )
  }

  return (
    <main
      dir={direction}
      className="min-h-screen flex items-center justify-center p-4"
    >
      <div className="w-full max-w-md space-y-6">

        <header className="text-center">
          <h1 className="text-3xl font-bold">
            E-QUIZ
          </h1>

          <p className="mt-2 text-gray-600 dark:text-gray-400">
            {getTranslation(locale, "auth.mfa_verify")}
          </p>

          <p className="mt-1 text-sm text-gray-500">
            {getTranslation(locale, "auth.mfa_required")}
          </p>
        </header>

        <div className="rounded-lg p-4 bg-blue-50 dark:bg-blue-900/20">
          {text.authenticator}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg p-4 bg-red-50 text-red-700 dark:bg-red-900/20 dark:text-red-300"
          >
            {error}
          </div>
        )}

        <form
          onSubmit={handleVerify}
          className="space-y-4"
          noValidate
        >
          <div>
            <label
              htmlFor="mfa-code"
              className="block mb-2 text-sm font-medium"
            >
              {getTranslation(locale, "auth.mfa_code")}
            </label>

            <input
              id="mfa-code"
              name="code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              required
              placeholder="000000"
              value={code}
              disabled={isLoading || authLoading}
              onChange={(event) =>
                setCode(
                  event.target.value
                    .replace(/\D/g, "")
                    .slice(0, 6)
                )
              }
              className="w-full px-4 py-3 border rounded-lg text-center text-2xl tracking-widest font-mono bg-white dark:bg-gray-800"
            />
          </div>

          <button
            type="submit"
            disabled={isLoading || authLoading}
            className={buttonClass}
          >
            {getTranslation(
              locale,
              isLoading || authLoading
                ? "auth.mfa_pending"
                : "auth.mfa_submit"
            )}
          </button>
        </form>

        <footer className="text-center text-sm text-gray-500">
          E-QUIZ
        </footer>

      </div>
    </main>
  )
}
