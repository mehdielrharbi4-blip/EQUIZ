"use client"
import { useEffect } from "react"
import Link from "next/link"
import { useLanguage } from "@/lib/context/LanguageProvider"

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const { direction, t } = useLanguage()
  useEffect(() => { console.error("Route error", error.digest ?? "unknown") }, [error])
  return <main dir={direction} className="min-h-screen grid place-items-center p-4">
    <section className="max-w-md space-y-4 text-center">
      <h1 className="text-2xl font-bold">{t("error.server_error")}</h1>
      <p>{t("ui.route_error")}</p>
      <button type="button" className="rounded border p-3" onClick={reset}>{t("common.retry")}</button>
      <Link className="block underline" href="/">{t("ui.home")}</Link>
    </section>
  </main>
}
