"use client"

import { createContext, useContext, useEffect, useState } from "react"
import type { ReactNode } from "react"
import { createClient } from "@/lib/supabase/client"
import { isUserMeResponse } from "@/lib/api/auth-contract"
import type { UserMeResponse } from "@/lib/api/auth-contract"
import { AuthCoordinator, initialAuthState } from "./auth-coordinator"
import type { AuthState, AuthUser } from "./auth-coordinator"

export type { AuthUser } from "./auth-coordinator"

interface AuthContextType extends AuthState {
  signIn: (email: string, password: string) => Promise<{ error: string | null }>
  signOut: () => Promise<void>
  refreshUser: () => Promise<AuthUser | null>
  isAuthenticated: boolean
  isAdmin: boolean
  isTeacher: boolean
  isStudent: boolean
  requiresMFA: boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

async function fetchUserProfile(token: string, signal: AbortSignal): Promise<UserMeResponse | null> {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
  const response = await fetch(`${apiUrl}/api/auth/me/`, {
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    cache: "no-store",
    signal,
  })
  if (!response.ok) return null
  const data: unknown = await response.json()
  return isUserMeResponse(data) ? data : null
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(initialAuthState)
  const [coordinator] = useState(() => new AuthCoordinator(createClient().auth, fetchUserProfile, setState))

  useEffect(() => {
    coordinator.start()
    return coordinator.stop
  }, [coordinator])

  const { user } = state
  return (
    <AuthContext.Provider value={{
      ...state,
      signIn: coordinator.signIn,
      signOut: coordinator.signOut,
      refreshUser: coordinator.refreshUser,
      isAuthenticated: !!user,
      isAdmin: user?.role === "ADMIN",
      isTeacher: user?.role === "TEACHER",
      isStudent: user?.role === "STUDENT",
      requiresMFA: user?.mfa_required === true,
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) throw new Error("useAuth must be used within an AuthProvider")
  return context
}
