"use client"

import React, { useEffect, useId, useMemo, useRef, useState } from "react"

type OptionItem = {
  value: string
  label: string
  disabled?: boolean
}

type EqSelectProps = Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "children"> & {
  children?: React.ReactNode
}

function collectOptions(children: React.ReactNode): OptionItem[] {
  const items: OptionItem[] = []
  React.Children.forEach(children, (child) => {
    if (!React.isValidElement(child)) return
    if (child.type === "option") {
      const props = child.props as React.OptionHTMLAttributes<HTMLOptionElement>
      const label =
        typeof props.children === "string"
          ? props.children
          : Array.isArray(props.children)
            ? props.children.map((c) => (typeof c === "string" || typeof c === "number" ? String(c) : "")).join("")
            : String(props.children ?? "")
      const val = props.value !== undefined ? String(props.value) : label
      items.push({ value: val, label, disabled: props.disabled })
    } else if (child.props && (child.props as { children?: React.ReactNode }).children) {
      items.push(...collectOptions((child.props as { children?: React.ReactNode }).children))
    }
  })
  return items
}

export function EqSelect({
  value,
  defaultValue,
  onChange,
  disabled,
  required,
  className = "",
  children,
  id,
  name,
  dir,
  "aria-label": ariaLabel,
}: EqSelectProps) {
  const autoId = useId()
  const controlId = id ?? autoId
  const containerRef = useRef<HTMLDivElement>(null)
  const options = useMemo(() => collectOptions(children), [children])
  const [open, setOpen] = useState(false)
  const [internalValue, setInternalValue] = useState(String(defaultValue ?? options[0]?.value ?? ""))

  const currentValue = value !== undefined ? String(value) : internalValue
  const selected = options.find((opt) => opt.value === currentValue) ?? options[0]

  useEffect(() => {
    if (!open) return
    function onPointerDown(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false)
    }
    document.addEventListener("mousedown", onPointerDown)
    document.addEventListener("keydown", onKeyDown)
    return () => {
      document.removeEventListener("mousedown", onPointerDown)
      document.removeEventListener("keydown", onKeyDown)
    }
  }, [open])

  function handleSelect(nextValue: string) {
    if (disabled) return
    if (value === undefined) setInternalValue(nextValue)
    setOpen(false)
    if (onChange) {
      const syntheticEvent = {
        target: { value: nextValue, name: name ?? "" },
        currentTarget: { value: nextValue, name: name ?? "" },
      } as React.ChangeEvent<HTMLSelectElement>
      onChange(syntheticEvent)
    }
  }

  return (
    <div ref={containerRef} className="eq-select relative w-full" dir={dir}>
      {name && <input type="hidden" name={name} value={currentValue} required={required} />}
      <button
        id={controlId}
        type="button"
        role="combobox"
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-label={ariaLabel}
        disabled={disabled}
        onClick={() => !disabled && setOpen((v) => !v)}
        className={`flex w-full items-center justify-between gap-2 rounded-xl border bg-white px-3.5 py-2.5 text-left text-sm font-semibold text-slate-900 transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500/30 ${
          open ? "border-blue-500 ring-2 ring-blue-500/20" : "border-slate-200 hover:border-slate-300"
        } ${disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer"} ${className}`}
      >
        <span className="truncate">{selected?.label ?? "—"}</span>
        <svg
          className={`h-4 w-4 shrink-0 text-slate-500 transition-transform duration-150 ${open ? "rotate-180 text-blue-600" : ""}`}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="m6 9 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {open && (
        <ul
          role="listbox"
          aria-labelledby={controlId}
          className="absolute left-0 right-0 z-50 mt-1.5 max-h-64 overflow-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg shadow-slate-900/10"
        >
          {options.map((opt, idx) => {
            const isSelected = opt.value === currentValue
            return (
              <li
                key={`${opt.value}-${idx}`}
                role="option"
                aria-selected={isSelected}
                onClick={() => !opt.disabled && handleSelect(opt.value)}
                className={`flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors duration-100 ${
                  opt.disabled
                    ? "cursor-not-allowed text-slate-400"
                    : isSelected
                      ? "bg-blue-50 font-semibold text-blue-700"
                      : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <span className="truncate">{opt.label}</span>
                {isSelected && (
                  <svg className="h-4 w-4 shrink-0 text-blue-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true">
                    <path d="M20 6 9 17l-5-5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
