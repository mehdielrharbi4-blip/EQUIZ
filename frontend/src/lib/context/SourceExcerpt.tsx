"use client"

import type { DraftSource } from "./rag-api"
import { isRtl, tRag, type Locale } from "../i18n/translations"

type SourceExcerptProps = {
  source: DraftSource
  locale: Locale
}

function getSupportMeta(score: number, locale: Locale) {
  const clamped = Number.isFinite(score) ? Math.max(0, Math.min(1, score)) : 0
  const percent = Math.round(clamped * 100)
  if (clamped >= 0.75) {
    return { level: "strong" as const, percent, label: tRag(locale, "rag.source.supportStrong") }
  }
  if (clamped >= 0.5) {
    return { level: "medium" as const, percent, label: tRag(locale, "rag.source.supportMedium") }
  }
  return { level: "weak" as const, percent, label: tRag(locale, "rag.source.supportWeak") }
}

function renderHighlightedExcerpt(excerpt: string, supportSentence: string, highlightAria: string) {
  const cleanExcerpt = excerpt ?? ""
  const needle = (supportSentence ?? "").trim()
  if (!needle) return cleanExcerpt

  const idx = cleanExcerpt.indexOf(needle)
  if (idx === -1) return cleanExcerpt

  return (
    <>
      {cleanExcerpt.slice(0, idx)}
      <mark className="eq-rag-highlight" aria-label={highlightAria}>
        {cleanExcerpt.slice(idx, idx + needle.length)}
      </mark>
      {cleanExcerpt.slice(idx + needle.length)}
    </>
  )
}

export function SourceExcerpt({ source, locale }: SourceExcerptProps) {
  const dir = isRtl(locale) ? "rtl" : "ltr"
  const support = getSupportMeta(source.support_score, locale)
  const sortedPages = Array.from(new Set(source.pages)).sort((a, b) => a - b)
  const pageLabel = sortedPages.length > 1 ? tRag(locale, "rag.source.pages") : tRag(locale, "rag.source.page")

  return (
    <aside
      className="eq-rag-source"
      dir={dir}
      aria-label={tRag(locale, "rag.source.title")}
    >
      <div className="eq-rag-source-head">
        <div className="eq-rag-source-meta">
          <span className="eq-rag-source-doc" title={source.document_name}>
            {source.document_name}
          </span>
          {sortedPages.length > 0 && (
            <ul className="eq-rag-page-pills" aria-label={pageLabel}>
              {sortedPages.map(page => (
                <li key={page} className="eq-rag-page-pill">
                  {tRag(locale, "rag.source.page")} {page}
                </li>
              ))}
            </ul>
          )}
        </div>

        <span
          className="eq-rag-support-badge"
          data-level={support.level}
          aria-label={`${tRag(locale, "rag.source.supportLabel")}: ${support.label} (${support.percent}%)`}
        >
          <span className="eq-rag-support-dot" aria-hidden="true" />
          <span>{support.label}</span>
          <strong className="eq-rag-support-pct">{support.percent} %</strong>
        </span>
      </div>

      <blockquote
        className="eq-rag-excerpt"
        aria-label={tRag(locale, "rag.source.excerptAria")}
      >
        {renderHighlightedExcerpt(
          source.excerpt,
          source.support_sentence,
          tRag(locale, "rag.source.highlightAria"),
        )}
      </blockquote>
    </aside>
  )
}
