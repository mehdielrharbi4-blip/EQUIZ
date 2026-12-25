"use client"

// The status is announced immediately; visual text is delayed to avoid flicker.
export function WorkspaceLoading({ label, compact = false }: { label: string; compact?: boolean }) {
  return <div className={`eq-quiet-loading${compact ? " eq-quiet-loading-compact" : ""}`} role="status" aria-live="polite">
    <span className="eq-quiet-loading-message"><span className="eq-loading-spinner" aria-hidden="true"/><span>{label.replace(/[.…]+$/u, "")}</span></span>
  </div>
}
