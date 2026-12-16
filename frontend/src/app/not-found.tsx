"use client"

import { useLanguage } from "@/lib/context/LanguageProvider"
import { getTranslation, TranslationKey } from "@/lib/i18n/translations"
import { useCallback } from "react"
import Link from "next/link"

export default function NotFound() {
  const { locale, direction } = useLanguage()

  const t = useCallback(
    (key: TranslationKey) => getTranslation(locale, key),
    [locale]
  )

  return (
    <div className="min-h-screen flex items-center justify-center p-4" dir={direction}>
      <div className="w-full max-w-md text-center">
        <div className="p-4 rounded-lg bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 mb-6">
          <svg className="w-12 h-12 mx-auto text-blue-600 dark:text-blue-400 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <h1 className="text-4xl font-bold text-gray-900 dark:text-gray-100 mb-2">404</h1>
          <p className="text-gray-600 dark:text-gray-400">
            {t("error.not_found")}
          </p>
        </div>

        <div className="space-y-3">
          <Link
            href="/login"
            className="w-full py-3 px-4 rounded-lg bg-blue-600 text-white font-medium hover:bg-blue-700 transition-colors inline-block"
          >
            {t("auth.sign_in")}
          </Link>
          <Link
            href="/"
            className="w-full py-3 px-4 rounded-lg border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 font-medium hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors inline-block"
          >
            Accueil
          </Link>
        </div>
      </div>
    </div>
  )
}