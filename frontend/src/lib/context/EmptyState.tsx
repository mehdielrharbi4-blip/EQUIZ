"use client"
import { useLanguage } from "./LanguageProvider"
import { ChoiceIcon } from "./QuizChoice"

const hints = {
  fr: "Les éléments seront disponibles dans cette section.",
  en: "Items will be available in this section.",
  ar: "ستتوفر العناصر في هذا القسم.",
} as const

export function EmptyState({ title }: { title: string }) {
  const { locale } = useLanguage()
  return <div className="eq-empty-state eq-report-empty" role="status"><span className="eq-hub-icon"><ChoiceIcon name="check" /></span><p>{title}</p><p>{hints[locale]}</p></div>
}
