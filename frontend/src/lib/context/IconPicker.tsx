"use client"
import { useEffect, useRef, useState } from "react"

export function IconPicker({ value, options, label, onChange }: { value: string; options: { icon: string; label: string }[]; label: string; onChange: (icon: string) => void }) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const outside = (e: MouseEvent) => { if (root.current && !root.current.contains(e.target as Node)) setOpen(false) }
    const escape = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false) }
    document.addEventListener("mousedown", outside)
    document.addEventListener("keydown", escape)
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", escape) }
  }, [open])
  return <div ref={root} className="eqx-icon">
    <button type="button" className="eqx-icon-trigger" aria-label={label} aria-expanded={open} onClick={() => setOpen(v => !v)}><span aria-hidden="true">{value}</span><small aria-hidden="true">&#9662;</small></button>
    {open && <div className="eqx-icon-grid" role="group" aria-label={label}>{options.map(o =>
      <button key={o.icon} type="button" title={o.label} aria-label={o.label} aria-pressed={o.icon === value} onClick={() => { onChange(o.icon); setOpen(false) }}>{o.icon}</button>)}</div>}
  </div>
}
