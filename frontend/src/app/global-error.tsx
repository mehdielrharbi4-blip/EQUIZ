"use client"
import { useEffect } from "react"

// This boundary replaces the root layout, including its providers and CSS.
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => { console.error("Global error", error.digest ?? "unknown") }, [error])
  return <html lang="fr">
    <head><title>E-QUIZ — Erreur</title><meta name="robots" content="noindex" /></head>
    <body style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", color: "#222", background: "#fff" }}>
      <main style={{ maxWidth: "36rem", margin: "4rem auto" }}>
        <h1>Erreur E-QUIZ</h1>
        <p>Impossible de charger la plateforme.</p>
        <button type="button" onClick={reset}>Réessayer</button>
        {/* A native GET deliberately reloads the root document if its layout failed. */}
        <form action="/" method="get" style={{ display: "inline", marginInlineStart: "1rem" }}>
          <button type="submit">Accueil</button>
        </form>
      </main>
    </body>
  </html>
}
