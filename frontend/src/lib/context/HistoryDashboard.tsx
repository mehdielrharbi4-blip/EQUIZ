"use client"
import { useSearchParams } from "next/navigation"
import { RoleDashboard } from "./RoleDashboard"

export function HistoryDashboard() {
  const completed=useSearchParams()?.get("completed") ?? "history"
  return <RoleDashboard key={completed} role="STUDENT" initialSection="history" />
}
