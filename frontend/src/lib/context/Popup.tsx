"use client"
import type { ReactNode } from "react"
import { EqModal } from "./EqModal"

export function Popup({ children, error = false, action, onClose }: { children: ReactNode; error?: boolean; action?: { label: string; run: () => void }; onClose: () => void }) {
  return (
    <EqModal open severity={error ? "error" : "info"} title={error ? "Attention" : "Information"} onClose={onClose}>
      <p role={error ? "alert" : "status"}>{children}</p>
      {action && <button type="button" onClick={action.run}>{action.label}</button>}
    </EqModal>
  )
}
