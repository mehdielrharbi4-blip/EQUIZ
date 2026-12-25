import "katex/dist/katex.min.css"
import type { Metadata, Viewport } from "next"
import localFont from "next/font/local"
import "./globals.css"
import "./retouches.css"
import "./selections.css"
import "./fast-workspace.css"
import "./interface-v9.css"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { AuthProvider } from "@/lib/context/AuthProvider"

const inter = localFont({ src: "./fonts/inter-latin.woff2", variable: "--font-equiz-inter", weight: "100 900", display: "swap" })
const geistMono = localFont({ src: "./fonts/geist-mono-latin.woff2", variable: "--font-geist-mono", weight: "100 900", display: "swap" })

export const metadata: Metadata = {
  title: "E-QUIZ — Plateforme d’évaluation intelligente",
  description: "Plateforme d'évaluation et de quiz en ligne pour l'éducation",
  keywords: ["quiz", "évaluation", "éducation", "e-learning", "formation"],
  authors: [{ name: "E-QUIZ Team" }],
  creator: "E-QUIZ",
  publisher: "E-QUIZ",
  robots: "noindex, nofollow",
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0f172a" },
  ],
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
}

interface LayoutProps {
  children: React.ReactNode
}

export default function RootLayout({ children }: LayoutProps) {
  return (
    <html
      lang="fr"
      className={`${inter.variable} ${geistMono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        <link rel="preload" as="image" href="/logo_emines_blanc_transparent.png" />
        <link rel="preload" as="image" href="/emines-logo.png" />
      </head>
      <body className="min-h-full flex flex-col">
        <ThemeProvider>
          <LanguageProvider>
            <AuthProvider>
              {children}
            </AuthProvider>
          </LanguageProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
