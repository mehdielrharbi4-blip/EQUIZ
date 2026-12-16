import type { AuthChangeEvent, Session, User } from "@supabase/supabase-js"
import type { UserMeResponse } from "@/lib/api/auth-contract"
import { AuthCoordinator, initialAuthState, LoginRoleMismatch } from "./auth-coordinator"
import type { AuthState } from "./auth-coordinator"

const user: User = {
  id: "11111111-1111-4111-8111-111111111111", aud: "authenticated",
  email: "test@example.com", app_metadata: {}, user_metadata: {},
  created_at: "2026-01-01T00:00:00Z",
}
function session(token: string, identity = user): Session {
  return { access_token: token, refresh_token: `refresh-${token}`, token_type: "bearer", expires_in: 3600, user: identity }
}
const a = session("token-a")
const b = session("token-b", { ...user, id: "33333333-3333-4333-8333-333333333333" })
const renewed = session("token-renewed")
const profile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222", nom: "Initial", prenom: "Test",
  email: "test@example.com", role: "STUDENT", statut: "ACTIF",
  langue_interface: "FR", theme_interface: "CLAIR", aal: "aal1",
}
const admin1: UserMeResponse = { ...profile, role: "ADMIN" }
const admin2: UserMeResponse = { ...admin1, aal: "aal2" }
const loginSuccess = (s: Session) => ({ data: { user: s.user, session: s }, error: null })
const sessionResult = (s: Session | null) => ({ data: { session: s }, error: null })
function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: unknown) => void
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}
// Drain only promise microtasks; tests do not depend on real network or sleeps.
async function flush() { for (let i = 0; i < 20; i++) await Promise.resolve() }

type Listener = (event: AuthChangeEvent, session: Session | null) => unknown
function harness() {
  let state: AuthState = initialAuthState
  let listener: Listener | null = null
  let currentSession: Session | null = null
  let unsubscribed = 0
  let logoutCalls = 0
  let loginCalls = 0
  const calls: { token: string; signal: AbortSignal }[] = []
  let read = async () => sessionResult(currentSession)
  let login: () => Promise<ReturnType<typeof loginSuccess> | { data: { user: null; session: null }; error: { message: string } }> = async () => loginSuccess(a)
  let logout: () => Promise<{ error: null | { message: string } }> = async () => ({ error: null })
  let load: (token: string, signal: AbortSignal) => Promise<UserMeResponse | null> = async () => profile
  const sdk = {
    getSession: () => read(),
    onAuthStateChange: (cb: Listener) => {
      listener = cb
      return { data: { subscription: { unsubscribe: () => { unsubscribed++; listener = null } } } }
    },
    signInWithPassword: () => { loginCalls++; return login() },
    signOut: () => { logoutCalls++; return logout() },
  }
  const coordinator = new AuthCoordinator(
    sdk as unknown as ConstructorParameters<typeof AuthCoordinator>[0],
    (token, signal) => { calls.push({ token, signal }); return load(token, signal) },
    (next) => { state = next },
  )
  return {
    coordinator, calls,
    get state() { return state }, get loginCalls() { return loginCalls },
    get logoutCalls() { return logoutCalls }, get unsubscribed() { return unsubscribed },
    get listener() { return listener },
    setSession(s: Session | null) { currentSession = s },
    setRead(fn: typeof read) { read = fn }, setLogin(fn: typeof login) { login = fn },
    setLogout(fn: typeof logout) { logout = fn }, setLoad(fn: typeof load) { load = fn },
    emit(event: AuthChangeEvent, s: Session | null) { currentSession = s; return listener?.(event, s) },
    async start(s: Session | null = null) { currentSession = s; coordinator.start(); await flush() },
  }
}

describe("AuthCoordinator concurrency", () => {
  it("waits for the initial Django profile before ending loading", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    h.setLoad(() => pending.promise)
    await h.start(a)
    expect(h.state.loading).toBe(true)
    expect(h.state.user).toBeNull()
    pending.resolve(profile); await flush()
    expect(h.state.user?.id).toBe(profile.id)
    expect(h.state.loading).toBe(false)
  })

  it("lets INITIAL_SESSION supersede an older getSession result", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof sessionResult>>()
    h.setRead(() => pending.promise)
    h.coordinator.start()
    expect(h.emit("INITIAL_SESSION", b)).toBe(undefined)
    await flush()
    pending.resolve(sessionResult(a)); await flush()
    expect(h.state.session?.access_token).toBe(b.access_token)
    expect(h.calls.map(c => c.token)).toEqual([b.access_token])
  })

  it("deduplicates matching INITIAL_SESSION and getSession", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    h.setLoad(() => pending.promise)
    await h.start(a)
    h.emit("INITIAL_SESSION", a); await flush()
    expect(h.calls).toHaveLength(1)
    pending.resolve(profile); await flush()
    expect(h.state.user?.id).toBe(profile.id)
  })

  it("does not duplicate profile requests when SIGNED_IN precedes signIn resolution", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof loginSuccess>>()
    await h.start(); h.setLogin(() => pending.promise)
    const result = h.coordinator.signIn("test", "password")
    expect(h.emit("SIGNED_IN", a)).toBe(undefined)
    await flush(); expect(h.calls).toHaveLength(0)
    pending.resolve(loginSuccess(a))
    expect(await result).toEqual({ error: null })
    expect(h.calls).toHaveLength(1)
  })

  it("rejects a second explicit login while the first is pending", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof loginSuccess>>()
    await h.start(); h.setLogin(() => pending.promise)
    const first = h.coordinator.signIn("test", "password")
    expect((await h.coordinator.signIn("other", "password")).error === null).toBe(false)
    expect(h.loginCalls).toBe(1)
    pending.resolve(loginSuccess(a)); await first
  })

  it("invalidates and aborts the old profile on external SIGNED_OUT", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    h.setLoad(() => pending.promise); await h.start(a)
    h.emit("SIGNED_OUT", null)
    expect(h.calls[0].signal.aborted).toBe(true)
    pending.resolve(profile); await flush()
    expect(h.state.user).toBeNull()
    expect(h.state.session).toBeNull()
    expect(h.state.loading).toBe(false)
  })

  it("keeps the new account when the older account response arrives last", async () => {
    const h = harness(), old = deferred<UserMeResponse>()
    h.setLoad(token => token === a.access_token ? old.promise : Promise.resolve({ ...profile, nom: "New" }))
    await h.start(a); h.emit("SIGNED_IN", b); await flush()
    expect(h.state.user?.nom).toBe("New")
    old.resolve(profile); await flush()
    expect(h.state.user?.supabaseUser.id).toBe(b.user.id)
    expect(h.state.user?.nom).toBe("New")
  })

  it("removes old privileges immediately during TOKEN_REFRESHED and on failure", async () => {
    const h = harness(), pending = deferred<UserMeResponse | null>()
    await h.start(a); h.setLoad(() => pending.promise)
    h.emit("TOKEN_REFRESHED", renewed)
    expect(h.state.user).toBeNull()
    expect(h.state.loading).toBe(true)
    pending.resolve(null); await flush()
    expect(h.state.user).toBeNull()
    expect(h.state.session?.access_token).toBe(renewed.access_token)
    expect(h.state.loading).toBe(false)
    expect(h.state.error === null).toBe(false)
  })

  it("reconfirms the profile after a token renewal", async () => {
    const h = harness()
    h.setLoad(async token => token === a.access_token ? admin1 : admin2)
    await h.start(a)
    expect(h.state.user?.role).toBe("ADMIN")
    h.emit("TOKEN_REFRESHED", renewed)
    expect(h.state.user).toBeNull()
    await flush()
    expect(h.state.user?.aal).toBe("aal2")
    const updated = await h.coordinator.refreshUser()
    expect(updated?.aal).toBe("aal2")
    expect(updated?.session.access_token).toBe(renewed.access_token)
  })

  it("handles an initial getSession rejection without a stuck loader", async () => {
    const h = harness()
    h.setRead(async () => { throw new Error("network") })
    await h.start()
    expect(h.state.user).toBeNull()
    expect(h.state.loading).toBe(false)
    expect(h.state.error === null).toBe(false)
  })

  it("removes privileges before local logout completes and reports SDK errors", async () => {
    const h = harness(), pending = deferred<{ error: { message: string } }>()
    await h.start(a); h.setLogout(() => pending.promise)
    const result = h.coordinator.signOut()
    expect(h.state.user).toBeNull()
    expect(h.state.loading).toBe(true)
    expect(h.state.logoutPending).toBe(true)
    pending.resolve({ error: { message: "network" } }); await result
    expect(h.state.logoutPending).toBeUndefined()
    expect(h.state.error).toBe("Déconnexion non confirmée. Réessayez.")
    expect(h.state.loading).toBe(false)
    h.emit("TOKEN_REFRESHED", renewed); await flush()
    expect(h.state.user).toBeNull()
  })

  it("handles a rejected signOut promise and permits a retry", async () => {
    const h = harness(); await h.start(a)
    h.setLogout(async () => { throw new Error("network") })
    await h.coordinator.signOut()
    expect(h.state.error === null).toBe(false)
    expect(h.state.loading).toBe(false)
    h.setLogout(async () => ({ error: null }))
    await h.coordinator.signOut()
    expect(h.logoutCalls).toBe(2)
    expect(h.state.error).toBeNull()
    expect(h.state.logoutPending).toBe(true)
  })

  it("waits for the pending SDK login before revoking the session", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof loginSuccess>>()
    await h.start(); h.setLogin(() => pending.promise)
    const signingIn = h.coordinator.signIn("test", "password")
    const signingOut = h.coordinator.signOut()
    expect(h.logoutCalls).toBe(0)
    h.emit("SIGNED_IN", a); pending.resolve(loginSuccess(a))
    expect((await signingIn).error === null).toBe(false)
    await signingOut
    expect(h.logoutCalls).toBe(1)
    expect(h.calls).toHaveLength(0)
    expect(h.state.user).toBeNull()
  })

  it("does not wait for a slow Django request to sign out", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    await h.start(); h.setLoad(() => pending.promise)
    const login = h.coordinator.signIn("test", "password"); await flush()
    await h.coordinator.signOut()
    expect(h.calls[0].signal.aborted).toBe(true)
    expect(h.state.user).toBeNull()
    pending.resolve(profile)
    expect((await login).error === null).toBe(false)
    expect(h.state.user).toBeNull()
  })

  it("unsubscribes on stop and ignores late results and callbacks", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    h.setLoad(() => pending.promise); await h.start(a)
    const callback = h.listener
    const snapshot = h.state
    h.coordinator.stop()
    expect(h.unsubscribed).toBe(1)
    expect(h.calls[0].signal.aborted).toBe(true)
    callback?.("SIGNED_IN", b); pending.resolve(profile); await flush()
    expect(h.state).toBe(snapshot)
  })

  it("does not reuse a refresh result across logout and a new login", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof sessionResult>>()
    await h.start(a); h.setRead(() => pending.promise)
    const refreshing = h.coordinator.refreshUser()
    await h.coordinator.signOut()
    await h.coordinator.signIn("test", "password")
    pending.resolve(sessionResult(a))
    expect(await refreshing).toBeNull()
    expect(h.state.user?.id).toBe(profile.id)
  })

  it("ignores late INITIAL_SESSION and TOKEN_REFRESHED after external logout", async () => {
    const h = harness(); await h.start(a)
    h.emit("SIGNED_OUT", null)
    h.emit("INITIAL_SESSION", a)
    h.emit("TOKEN_REFRESHED", renewed); await flush()
    expect(h.state.user).toBeNull()
    expect(h.calls).toHaveLength(1)
  })

  it("does not report a successful login if another session supersedes it", async () => {
    const h = harness(), old = deferred<UserMeResponse>()
    await h.start()
    h.setLoad(token => token === a.access_token ? old.promise : Promise.resolve({ ...profile, nom: "New" }))
    const login = h.coordinator.signIn("test", "password"); await flush()
    h.emit("SIGNED_IN", b); await flush()
    old.resolve(profile)
    expect((await login).error === null).toBe(false)
    expect(h.state.user?.supabaseUser.id).toBe(b.user.id)
  })

  it("ignores callbacks from a previous subscription after restart", async () => {
    const h = harness(); await h.start(a)
    const oldListener = h.listener
    h.coordinator.stop(); await h.start(b)
    oldListener?.("SIGNED_OUT", null); await flush()
    expect(h.state.user?.supabaseUser.id).toBe(b.user.id)
  })

  it("refuses a conflicting token even when the account identity matches", async () => {
    const h = harness(), pending = deferred<ReturnType<typeof loginSuccess>>()
    await h.start(); h.setLogin(() => pending.promise)
    const login = h.coordinator.signIn("test", "password")
    h.emit("TOKEN_REFRESHED", renewed)
    pending.resolve(loginSuccess(a))
    expect((await login).error === null).toBe(false)
    expect(h.calls).toHaveLength(0)
    expect(h.state.user).toBeNull()
    expect(h.state.loading).toBe(false)
  })

  it("reuses the matching renewal event while an explicit session read is pending", async () => {
    const h = harness(), read = deferred<ReturnType<typeof sessionResult>>()
    h.setLoad(async token => token === a.access_token ? admin1 : admin2)
    await h.start(a)
    h.setRead(() => read.promise)
    const refreshing = h.coordinator.refreshUser()
    h.emit("TOKEN_REFRESHED", renewed); await flush()
    read.resolve(sessionResult(renewed))
    expect((await refreshing)?.aal).toBe("aal2")
    expect(h.calls.map(c => c.token)).toEqual([a.access_token, renewed.access_token])
  })

  it("fails closed when the Django profile request rejects", async () => {
    const h = harness(); await h.start()
    h.setLoad(async () => { throw new Error("network") })
    expect((await h.coordinator.signIn("test", "password")).error === null).toBe(false)
    expect(h.state.user).toBeNull()
    expect(h.state.session?.access_token).toBe(a.access_token)
    expect(h.state.loading).toBe(false)
  })

  it.each(["STUDENT", "TEACHER", "ADMIN"] as const)("checks all portals for actual role %s", async role => {
    for (const expected of ["STUDENT", "TEACHER", "ADMIN"] as const) {
      const h = harness(); await h.start()
      h.setLoad(async () => ({ ...profile, role }))
      const result = await h.coordinator.signIn("test", "password", expected)
      expect(result.error).toBe(role === expected ? null : "LOGIN_ROLE_MISMATCH")
      expect(h.state.user?.role ?? null).toBe(role === expected ? role : null)
      expect(h.logoutCalls).toBe(role === expected ? 0 : 1)
      if (role !== expected) {
        expect(h.state.session).toBeNull()
        h.emit("SIGNED_IN", a); await flush()
        expect(h.state.user).toBeNull()
      }
      h.coordinator.stop()
    }
  })

  it("rejects a server-side portal mismatch and clears the session", async () => {
    const h = harness(); await h.start()
    h.setLoad(async () => { throw new LoginRoleMismatch() })
    expect(await h.coordinator.signIn("test", "password", "TEACHER")).toEqual({ error: "LOGIN_ROLE_MISMATCH" })
    expect(h.state.user).toBeNull()
    expect(h.state.session).toBeNull()
    expect(h.logoutCalls).toBe(1)
  })

  it("does not publish a session before role verification finishes", async () => {
    const h = harness(), pending = deferred<UserMeResponse>()
    await h.start(); h.setLoad(() => pending.promise)
    const result = h.coordinator.signIn("test", "password", "TEACHER")
    await flush(); h.emit("SIGNED_IN", a); await flush()
    expect(h.state.session).toBeNull()
    expect(h.state.user).toBeNull()
    pending.resolve(profile)
    expect((await result).error).toBe("LOGIN_ROLE_MISMATCH")
    expect(h.state.user).toBeNull()
  })

})
