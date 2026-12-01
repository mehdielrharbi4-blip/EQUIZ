import type { Metadata, Viewport } from "next"
import { Inter, Noto_Sans_Arabic, Geist_Mono } from "next/font/google"
import "./globals.css"
import { ThemeProvider } from "@/lib/context/ThemeProvider"
import { LanguageProvider } from "@/lib/context/LanguageProvider"
import { AuthProvider } from "@/lib/context/AuthProvider"

const inter = Inter({ variable: "--font-equiz-inter", subsets: ["latin"], display: "swap" })
const arabic = Noto_Sans_Arabic({ variable: "--font-equiz-arabic", subsets: ["arabic"], display: "swap" })

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
})

export const metadata: Metadata = {
  title: "E-QUIZ - Plateforme d'évaluation en ligne",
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
      className={`${inter.variable} ${arabic.variable} ${geistMono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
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
