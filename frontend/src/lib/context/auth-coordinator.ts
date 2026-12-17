import type { AuthChangeEvent, Session, SupabaseClient, User } from "@supabase/supabase-js"
import type { UserMeResponse } from "@/lib/api/auth-contract"

export interface AuthUser extends UserMeResponse {
  supabaseUser: User
  session: Session
}

export interface AuthState {
  user: AuthUser | null
  supabaseUser: User | null
  session: Session | null
  loading: boolean
  logoutPending?: boolean
  error: string | null
}

export const initialAuthState: AuthState = {
  user: null, supabaseUser: null, session: null, loading: true, error: null,
}

type AuthApi = Pick<SupabaseClient["auth"], "getSession" | "onAuthStateChange" | "signInWithPassword" | "signOut">
type ProfileLoader = (token: string, signal: AbortSignal, expectedRole?: UserMeResponse["role"]) => Promise<UserMeResponse | null>
type Job = {
  session: Session
  controller: AbortController
  generation: number
  settled: boolean
  result: AuthUser | null
  error?: string
  promise: Promise<AuthUser | null>
}

export class LoginRoleMismatch extends Error {
  constructor() { super("LOGIN_ROLE_MISMATCH") }
}

const PROFILE_ERROR = "Impossible de confirmer le profil E-QUIZ."
const SESSION_ERROR = "Impossible de confirmer la session Supabase."
const INTERRUPTED = "Opération d'authentification interrompue."
const LOGOUT_ERROR = "Déconnexion non confirmée. Réessayez."

function sameSession(a: Session, b: Session): boolean {
  return a.access_token === b.access_token && a.user.id === b.user.id
}

// Coordinates browser state only. Django still authorizes every protected request.
export class AuthCoordinator {
  private active = false
  private generation = 0
  private boundary = 0
  private signedOutObserved = false
  private job: Job | null = null
  private currentUser: AuthUser | null = null
  private unsubscribe: (() => void) | null = null
  private seenEvent = false
  private seenInitial = false
  private blocked = false
  private signingIn = false
  private signingOut = false
  private sdkLogin: ReturnType<AuthApi["signInWithPassword"]> | null = null
  private loginPhase: { session?: Session | null } | null = null

  constructor(
    private readonly auth: AuthApi,
    private readonly loadProfile: ProfileLoader,
    private readonly publish: (state: AuthState) => void,
  ) {}

  private current(generation: number): boolean {
    return this.active && this.generation === generation
  }

  private invalidate(): number {
    this.generation += 1
    this.job?.controller.abort()
    this.job = null
    return this.generation
  }

  private write(session: Session | null, user: AuthUser | null, loading: boolean, error: string | null, logoutPending = false) {
    if (!this.active) return
    this.currentUser = user
    this.publish({ user, supabaseUser: session?.user ?? null, session, loading, error, ...(logoutPending ? { logoutPending: true } : {}) })
  }

  private clear(error: string | null = null, loading = false) {
    this.write(null, null, loading, error)
  }

  // A single profile job per current session. No SDK method is called here.
  private confirm(session: Session, reuseConfirmed = false, expectedRole?: UserMeResponse["role"]): Promise<AuthUser | null> {
    if (!this.active || this.blocked || !session.access_token || !session.user?.id) {
      return Promise.resolve(null)
    }
    if (this.job && sameSession(this.job.session, session) &&
        (!this.job.settled || (reuseConfirmed && this.job.result))) {
      return this.job.promise
    }
    const generation = this.invalidate()
    const controller = new AbortController()
    const keepUser = !expectedRole && this.currentUser && this.currentUser.supabaseUser?.id === session.user.id ? this.currentUser : null
    this.write(expectedRole ? null : session, keepUser, !keepUser, null)
    const job: Job = {
      session, generation, controller, settled: false, result: null,
      promise: Promise.resolve(null),
    }
    this.job = job
    // Defer network work; the Supabase event callback itself returns synchronously.
    job.promise = Promise.resolve().then(async () => {
      if (!this.current(generation)) return null
      let profile: UserMeResponse | null = null
      try {
        profile = await this.loadProfile(session.access_token, controller.signal, expectedRole)
      } catch (error) {
        if (error instanceof LoginRoleMismatch) job.error = "LOGIN_ROLE_MISMATCH"
        // An aborted or failed request must never restore authorization.
      }
      if (!this.current(generation) || this.blocked) return null
      if (expectedRole && profile && profile.role !== expectedRole) {
        job.error = "LOGIN_ROLE_MISMATCH"
        profile = null
      }
      if (expectedRole && this.loginPhase?.session && !sameSession(this.loginPhase.session, session)) {
        job.error = INTERRUPTED
        profile = null
      }
      const user = profile ? { ...profile, supabaseUser: session.user, session } : null
      job.settled = true
      job.result = user
      if (!user && expectedRole) this.clear(job.error ?? PROFILE_ERROR, true)
      else this.write(session, user, false, user ? null : PROFILE_ERROR)
      return user
    })
    return job.promise
  }

  private onEvent = (event: AuthChangeEvent, session: Session | null): void => {
    if (!this.active || this.blocked) return
    if (event === "INITIAL_SESSION") {
      if (this.seenInitial || this.seenEvent || this.signingIn) return
      this.seenInitial = true
    } else {
      this.seenEvent = true
    }
    if (event === "SIGNED_OUT" || !session) {
      this.boundary += 1
      this.signedOutObserved = true
      this.invalidate()
      this.clear()
      if (this.loginPhase) this.loginPhase.session = null
      return
    }
    if (this.signedOutObserved && event !== "SIGNED_IN") return
    if (event === "SIGNED_IN") this.signedOutObserved = false
    if (!session.access_token || !session.user?.id) {
      this.invalidate()
      this.clear(SESSION_ERROR)
      return
    }
    // signInWithPassword can emit SIGNED_IN before its promise resolves.
    // Record the event rather than initiating an independent profile request.
    if (this.loginPhase) {
      this.loginPhase.session = session
      return
    }
    void this.confirm(session, event === "INITIAL_SESSION" || (event === "SIGNED_IN" && this.signingIn))
  }

  start = (): void => {
    if (this.active) return
    this.active = true
    this.seenEvent = false
    this.seenInitial = false
    this.clear(null, !this.blocked)
    const generation = this.generation
    const boundary = this.boundary
    try {
      let subscribed = true
      const { data: { subscription } } = this.auth.onAuthStateChange((event, session) => {
        if (subscribed) this.onEvent(event, session)
      })
      this.unsubscribe = () => {
        subscribed = false
        subscription.unsubscribe()
      }
      // Also support clients that do not emit INITIAL_SESSION immediately.
      void this.readSession(generation, boundary)
    } catch {
      if (this.current(generation)) this.clear(SESSION_ERROR)
    }
  }

  stop = (): void => {
    this.active = false
    this.boundary += 1
    this.invalidate()
    this.unsubscribe?.()
    this.unsubscribe = null
  }

  private async readSession(generation: number, boundary: number): Promise<AuthUser | null> {
    try {
      const { data: { session }, error } = await this.auth.getSession()
      if (!this.active || this.blocked || this.boundary !== boundary) return null
      if (!this.current(generation)) {
        // An event may have supplied the same session while getSession was pending.
        const job = this.job
        if (!error && session && job && sameSession(job.session, session)) {
          const user = await job.promise
          return this.current(job.generation) ? user : null
        }
        return null
      }
      if (error || (session && (!session.access_token || !session.user?.id))) {
        this.clear(SESSION_ERROR)
        return null
      }
      if (!session) {
        this.clear()
        return null
      }
      const pending = this.confirm(session)
      const job = this.job
      const user = await pending
      return job && this.current(job.generation) ? user : null
    } catch {
      if (this.current(generation)) this.clear(SESSION_ERROR)
      return null
    }
  }

  refreshUser = async (): Promise<AuthUser | null> => {
    if (!this.active || this.blocked || this.signedOutObserved || this.signingIn || this.signingOut) return null
    const generation = this.invalidate()
    this.clear(null, true)
    return this.readSession(generation, this.boundary)
  }

  signIn = async (email: string, password: string, expectedRole?: UserMeResponse["role"]): Promise<{ error: string | null }> => {
    if (!this.active || this.signingIn || this.signingOut) return { error: INTERRUPTED }
    this.signingIn = true
    this.boundary += 1
    this.signedOutObserved = false
    this.blocked = false
    this.seenEvent = true
    const generation = this.invalidate()
    this.clear(null, true)
    const phase: { session?: Session | null } = {}
    this.loginPhase = phase
    const fail = (message: string) => {
      if (this.current(generation)) {
        // Do not restore a previous stored session after a failed explicit login.
        this.blocked = true
        this.clear(message)
      }
      return { error: message }
    }
    try {
      const request = this.auth.signInWithPassword({ email, password })
      this.sdkLogin = request
      const { data, error } = await request
      this.sdkLogin = null
      if (!expectedRole) this.loginPhase = null
      if (!this.current(generation) || this.blocked) return { error: INTERRUPTED }
      if (error) return fail(error.message)
      if (!data.session?.access_token || !data.user?.id || data.user.id !== data.session.user?.id) {
        return fail(SESSION_ERROR)
      }
      if (phase.session === null) return fail(INTERRUPTED)
      if (phase.session && !sameSession(phase.session, data.session)) {
        // A different session was reported during this login; fail closed.
        return fail(INTERRUPTED)
      }
      const session = data.session
      const pending = this.confirm(session, false, expectedRole)
      const job = this.job
      const user = await pending
      if (!job || !this.current(job.generation) || this.blocked) return { error: INTERRUPTED }
      if (!user && expectedRole) {
        // Never admit a mismatched or unconfirmed profile. End only this session.
        this.blocked = true
        const cleanupGeneration = this.invalidate()
        let message = job.error ?? PROFILE_ERROR
        this.clear(message, true)
        try {
          const { error: cleanupError } = await this.auth.signOut({ scope: "local" })
          if (cleanupError) message = "LOGIN_SESSION_CLEANUP_FAILED"
        } catch {
          message = "LOGIN_SESSION_CLEANUP_FAILED"
        }
        if (this.current(cleanupGeneration)) this.clear(message)
        return { error: message }
      }
      return { error: user ? null : PROFILE_ERROR }
    } catch {
      return fail("Erreur de communication pendant la connexion.")
    } finally {
      this.loginPhase = null
      this.sdkLogin = null
      this.signingIn = false
    }
  }

  signOut = async (): Promise<boolean> => {
    if (!this.active || this.signingOut) return false
    this.signingOut = true
    this.boundary += 1
    this.blocked = true
    this.seenEvent = true
    const generation = this.invalidate()
    // Remove privileges immediately, before the SDK sign-out finishes.
    this.write(null, null, true, null, true)
    try {
      // If the SDK is still creating a session, revoke it only after it finishes.
      // Do not wait for a pending Django request: it has already been invalidated.
      const login = this.sdkLogin
      if (login) await login.catch(() => undefined)
      const { error } = await this.auth.signOut()
      if (this.current(generation)) {
        if (error) this.clear(LOGOUT_ERROR)
        else this.write(null, null, false, null, true)
      }
      return !error
    } catch {
      if (this.current(generation)) this.clear(LOGOUT_ERROR)
      return false
    } finally {
      this.signingOut = false
    }
  }
}
