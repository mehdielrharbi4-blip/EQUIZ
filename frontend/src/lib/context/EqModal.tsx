'use client'
import type { ReactNode } from 'react'

type EqModalProps = {
  open: boolean
  title?: string
  severity?: 'info' | 'success' | 'error'
  onClose: () => void
  children: ReactNode
}

export function EqModal({ open, title, severity = 'info', onClose, children }: EqModalProps) {
  if (!open) return null
  return (
    <div className="eq-center-modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="eq-center-modal" data-severity={severity} onClick={(e) => e.stopPropagation()}>
        {title ? <h3 className="eq-center-modal-title">{title}</h3> : null}
        <div className="eq-center-modal-body">{children}</div>
        <div className="eq-center-modal-actions">
          <button type="button" className="v8-secondary v8-auto" onClick={onClose}>
            Fermer
          </button>
        </div>
      </div>
    </div>
  )
}
