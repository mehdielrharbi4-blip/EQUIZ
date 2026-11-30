import {
  renderHook,
  waitFor,
  act,
} from "@testing-library/react"

import type {
  Session,
  User,
} from "@supabase/supabase-js"

import type {
  UserMeResponse,
} from "@/lib/api/django"

import {
  AuthProvider,
  useAuth,
} from "@/lib/context/AuthProvider"

// ======================================================
// 1. SUPABASE MOCK
// ======================================================

const mockSupabase = {
  auth: {
    getSession: jest.fn(),
    onAuthStateChange: jest.fn(),
    signInWithPassword: jest.fn(),
    signOut: jest.fn(),
  },
}

jest.mock("@/lib/supabase/client", () => ({
  createClient: () => mockSupabase,
}))

// ======================================================
// 2. DJANGO FETCH MOCK
// ======================================================

const mockFetch = jest.fn()

global.fetch = mockFetch

// ======================================================
// 3. TEST FIXTURES
// ======================================================

const mockUser: User = {
  id: "11111111-1111-4111-8111-111111111111",

  aud: "authenticated",
  role: "authenticated",

  email: "test@test.com",

  app_metadata: {},
  user_metadata: {},

  created_at: "2026-01-01T00:00:00Z",
}

const mockSession: Session = {
  access_token: "test-access-token",
  refresh_token: "test-refresh-token",

  token_type: "bearer",
  expires_in: 3600,

  user: mockUser,
}

const mockProfile: UserMeResponse = {
  id: "22222222-2222-4222-8222-222222222222",
  nom: "Test",
  prenom: "User",
  email: "test@test.com",
  role: "STUDENT",
  statut: "ACTIF",
  langue_interface: "FR",
  theme_interface: "CLAIR",
  aal: "aal1",
  mfa_required: false,
}

type SignInResult =
  | {
      data: {
        user: User
        session: Session
      }
      error: null
    }
  | {
      data: {
        user: null
        session: null
      }
      error: {
        message: string
      }
    }

// Successful Supabase authentication.
const successfulLogin: SignInResult = {
  data: {
    user: mockUser,
    session: mockSession,
  },
  error: null,
}

// Rejected Supabase authentication.
const failedLogin: SignInResult = {
  data: {
    user: null,
    session: null,
  },
  error: {
    message: "Invalid login credentials",
  },
}

const credentials = {
  email: "test@test.com",
  password: "password",
}

// ======================================================
// 4. RESPONSE HELPERS
// ======================================================

function profileResponse(
  overrides: Partial<UserMeResponse> = {}
) {
  const profile = { ...mockProfile, ...overrides }
  profile.mfa_required = profile.role === "ADMIN" && profile.aal === "aal1"

  return {
    ok: true,
    status: 200,
    json: async (): Promise<UserMeResponse> => profile,
  }
}

function errorResponse(status: number) {
  return {
    ok: false,
    status,

    json: async () => ({
      detail: "Authentication unavailable",
      code: `HTTP_${status}`,
    }),
  }
}

function configureSession(
  overrides: Partial<UserMeResponse> = {},
  session: Session = mockSession
) {
  mockSupabase.auth.getSession
    .mockResolvedValue({
      data: {
        session,
      },
      error: null,
    })

  mockFetch.mockResolvedValue(
    profileResponse(overrides)
  )
}

// ======================================================
// 5. RENDER HELPER
// ======================================================

async function renderAuth() {
  const hook = renderHook(
    () => useAuth(),
    {
      wrapper: AuthProvider,
    }
  )

  await waitFor(() => {
    expect(
      hook.result.current.loading
    ).toBe(false)
  })

  return hook
}

// ======================================================
// 6. TEST ISOLATION
// ======================================================

beforeEach(() => {
  jest.clearAllMocks()

  mockFetch.mockReset()

  mockSupabase.auth.getSession.mockReset()

  mockSupabase.auth.onAuthStateChange
    .mockReset()

  mockSupabase.auth.signInWithPassword
    .mockReset()

  mockSupabase.auth.signOut.mockReset()

  // Default: no authenticated session.
  mockSupabase.auth.getSession
    .mockResolvedValue({
      data: {
        session: null,
      },
      error: null,
    })

  // Default authentication subscription.
  mockSupabase.auth.onAuthStateChange
    .mockReturnValue({
      data: {
        subscription: {
          unsubscribe: jest.fn(),
        },
      },
    })

  // Default login response is a rejection.
  mockSupabase.auth.signInWithPassword
    .mockResolvedValue(failedLogin)

  mockSupabase.auth.signOut
    .mockResolvedValue({
      error: null,
    })

  // Prevent undefined HTTP responses.
  // Successful profile responses must be configured
  // explicitly by each relevant test.
  mockFetch.mockResolvedValue(
    errorResponse(503)
  )
})

// ======================================================
// 7. AUTH PROVIDER TESTS
// ======================================================

describe("AuthProvider", () => {
  // ====================================================
  // GROUP A — INITIAL STATE
  // 3 tests
  // ====================================================

  describe("Initial state", () => {
    it("shows loading initially", async () => {
      type SessionResult = {
        data: {
          session: null
        }
        error: null
      }

      let resolveSession!: (
        value: SessionResult
      ) => void

      const pendingSession =
        new Promise<SessionResult>(
          (resolve) => {
            resolveSession = resolve
          }
        )

      mockSupabase.auth.getSession
        .mockReturnValue(pendingSession)

      const { result } = renderHook(
        () => useAuth(),
        {
          wrapper: AuthProvider,
        }
      )

      try {
        expect(result.current.loading)
          .toBe(true)

        expect(result.current.user)
          .toBeNull()
      } finally {
        await act(async () => {
          resolveSession({
            data: {
              session: null,
            },
            error: null,
          })
        })
      }

      expect(result.current.loading)
        .toBe(false)
    })

    it("sets loading to false after initial session check", async () => {
      const { result } = await renderAuth()

      expect(result.current.loading)
        .toBe(false)

      expect(
        mockSupabase.auth.getSession
      ).toHaveBeenCalledTimes(1)
    })

    it("is not authenticated when no session", async () => {
      const { result } = await renderAuth()

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.user)
        .toBeNull()

      expect(result.current.session)
        .toBeNull()

      expect(mockFetch)
        .not.toHaveBeenCalled()
    })
  })

  // ====================================================
  // GROUP B — SIGN IN
  // 3 tests
  // ====================================================

  describe("signIn", () => {
    it("calls supabase signInWithPassword and confirms the Django profile", async () => {
      mockSupabase.auth.signInWithPassword
        .mockResolvedValue(successfulLogin)

      mockFetch.mockResolvedValue(
        profileResponse()
      )

      const { result } = await renderAuth()

      await act(async () => {
        const response =
          await result.current.signIn(
            credentials.email,
            credentials.password
          )

        expect(response.error)
          .toBeNull()
      })

      expect(
        mockSupabase.auth.signInWithPassword
      ).toHaveBeenCalledTimes(1)

      expect(
        mockSupabase.auth.signInWithPassword
      ).toHaveBeenCalledWith(credentials)

      expect(mockFetch)
        .toHaveBeenCalledWith(
          expect.stringMatching(
            /\/api\/auth\/me\/$/
          ),
          expect.objectContaining({
            headers: expect.objectContaining({
              Authorization:
                "Bearer test-access-token",
            }),
            cache: "no-store",
          })
        )

      expect(
        result.current.isAuthenticated
      ).toBe(true)

      expect(result.current.user?.id)
        .toBe(mockProfile.id)

      expect(result.current.isStudent)
        .toBe(true)

      expect(result.current.loading)
        .toBe(false)
    })

    it("sets error on invalid credentials", async () => {
      mockSupabase.auth.signInWithPassword
        .mockResolvedValue(failedLogin)

      const { result } = await renderAuth()

      await act(async () => {
        const response =
          await result.current.signIn(
            credentials.email,
            credentials.password
          )

        expect(response.error)
          .toBe("Invalid login credentials")
      })

      expect(result.current.error)
        .toBe("Invalid login credentials")

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.user)
        .toBeNull()

      expect(result.current.loading)
        .toBe(false)

      expect(mockFetch)
        .not.toHaveBeenCalled()
    })

    it("sets loading during sign in and refuses an unavailable Django profile", async () => {
      let resolveSignIn!: (
        value: SignInResult
      ) => void

      const pendingLogin =
        new Promise<SignInResult>(
          (resolve) => {
            resolveSignIn = resolve
          }
        )

      mockSupabase.auth.signInWithPassword
        .mockReturnValue(pendingLogin)

      mockFetch.mockResolvedValue(
        errorResponse(503)
      )

      const { result } = await renderAuth()

      let pendingResult!:
        Promise<{ error: string | null }>

      act(() => {
        pendingResult =
          result.current.signIn(
            credentials.email,
            credentials.password
          )
      })

      try {
        expect(result.current.loading)
          .toBe(true)

        expect(
          result.current.isAuthenticated
        ).toBe(false)
      } finally {
        await act(async () => {
          resolveSignIn(successfulLogin)

          const response =
            await pendingResult

          expect(response.error)
            .not.toBeNull()
        })
      }

      expect(result.current.loading)
        .toBe(false)

      expect(result.current.user)
        .toBeNull()

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.error)
        .toBe(
          "Impossible de confirmer le profil E-QUIZ."
        )

      expect(
        mockSupabase.auth.signOut
      ).not.toHaveBeenCalled()

      // Preserve the Supabase session during
      // temporary Django unavailability.
      expect(result.current.session)
        .toEqual(mockSession)
    })
  })

  // ====================================================
  // GROUP C — AUTHENTICATION FAILURE SAFETY
  // 12 tests
  // ====================================================

  describe("Authentication failure safety", () => {
    it.each([401, 403, 503])(
      "rejects login when Django returns HTTP %i",
      async (status) => {
        mockSupabase.auth.signInWithPassword
          .mockResolvedValue(successfulLogin)

        mockFetch.mockResolvedValue(
          errorResponse(status)
        )

        const { result } = await renderAuth()

        await act(async () => {
          const response =
            await result.current.signIn(
              credentials.email,
              credentials.password
            )

          expect(response.error)
            .not.toBeNull()
        })

        expect(result.current.user)
          .toBeNull()

        expect(
          result.current.isAuthenticated
        ).toBe(false)

        expect(result.current.isAdmin)
          .toBe(false)

        expect(result.current.isTeacher)
          .toBe(false)

        expect(result.current.isStudent)
          .toBe(false)

        expect(result.current.loading)
          .toBe(false)

        expect(mockFetch)
          .toHaveBeenCalledTimes(1)
      }
    )

    it.each([
      ["null profile", null],
      ["empty profile", {}],
      ["translated role", { ...mockProfile, role: "Étudiant" }],
      ["inactive profile", { ...mockProfile, statut: "DESACTIVE" }],
      ["invalid MFA level", { ...mockProfile, aal: "unknown" }],
      ["inconsistent MFA flag", { ...mockProfile, role: "ADMIN", mfa_required: false }],
      ["unexpected technical field", { ...mockProfile, session_id: "unexpected" }],
    ])("rejects HTTP 200 with %s", async (_label, body) => {
      mockSupabase.auth.signInWithPassword.mockResolvedValue(successfulLogin)
      mockFetch.mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => body,
      })

      const { result } = await renderAuth()

      await act(async () => {
        const response = await result.current.signIn(
          credentials.email, credentials.password
        )
        expect(response.error).not.toBeNull()
      })

      expect(result.current.user).toBeNull()
      expect(result.current.isAuthenticated).toBe(false)
      expect(result.current.loading).toBe(false)
    })

    it("rejects login without a Supabase session", async () => {
      mockSupabase.auth.signInWithPassword
        .mockResolvedValue({
          data: {
            user: null,
            session: null,
          },
          error: null,
        })

      const { result } = await renderAuth()

      await act(async () => {
        const response =
          await result.current.signIn(
            credentials.email,
            credentials.password
          )

        expect(response.error)
          .not.toBeNull()
      })

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.user)
        .toBeNull()

      expect(result.current.session)
        .toBeNull()

      expect(result.current.loading)
        .toBe(false)

      expect(mockFetch)
        .not.toHaveBeenCalled()
    })

    it("clears loading after a Supabase network failure", async () => {
      mockSupabase.auth.signInWithPassword
        .mockRejectedValue(
          new Error("Network unavailable")
        )

      const { result } = await renderAuth()

      await act(async () => {
        const response =
          await result.current.signIn(
            credentials.email,
            credentials.password
          )

        expect(response.error)
          .not.toBeNull()
      })

      expect(result.current.user)
        .toBeNull()

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.loading)
        .toBe(false)

      expect(result.current.error)
        .toBe(
          "Erreur de communication pendant la connexion."
        )

      expect(mockFetch)
        .not.toHaveBeenCalled()
    })
  })

  // ====================================================
  // GROUP D — SIGN OUT
  // 2 tests
  // ====================================================

  describe("signOut", () => {
    it("calls supabase signOut", async () => {
      const { result } = await renderAuth()

      await act(async () => {
        await result.current.signOut()
      })

      expect(
        mockSupabase.auth.signOut
      ).toHaveBeenCalledTimes(1)

      expect(result.current.loading)
        .toBe(false)
    })

    it("clears authenticated user state on sign out", async () => {
      configureSession()

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(
          result.current.isAuthenticated
        ).toBe(true)
      })

      await act(async () => {
        await result.current.signOut()
      })

      expect(result.current.user)
        .toBeNull()

      expect(result.current.supabaseUser)
        .toBeNull()

      expect(result.current.session)
        .toBeNull()

      expect(
        result.current.isAuthenticated
      ).toBe(false)

      expect(result.current.isAdmin)
        .toBe(false)

      expect(result.current.isTeacher)
        .toBe(false)

      expect(result.current.isStudent)
        .toBe(false)

      expect(result.current.loading)
        .toBe(false)
    })
  })

  // ====================================================
  // GROUP E — ROLE DETECTION
  // 5 tests
  // ====================================================

  describe("Role detection", () => {
    it("detects admin role", async () => {
      configureSession({
        role: "ADMIN",
        aal: "aal2",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.isAdmin)
          .toBe(true)
      })

      expect(result.current.isTeacher)
        .toBe(false)

      expect(result.current.isStudent)
        .toBe(false)

      expect(
        result.current.isAuthenticated
      ).toBe(true)
    })

    it("detects teacher role", async () => {
      configureSession({
        role: "TEACHER",
        aal: "aal1",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.isTeacher)
          .toBe(true)
      })

      expect(result.current.isAdmin)
        .toBe(false)

      expect(result.current.isStudent)
        .toBe(false)

      expect(result.current.requiresMFA)
        .toBe(false)
    })

    it("detects student role", async () => {
      configureSession({
        role: "STUDENT",
        aal: "aal1",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.isStudent)
          .toBe(true)
      })

      expect(result.current.isAdmin)
        .toBe(false)

      expect(result.current.isTeacher)
        .toBe(false)

      expect(result.current.requiresMFA)
        .toBe(false)
    })

    it("detects MFA requirement for AAL1 admin", async () => {
      configureSession({
        role: "ADMIN",
        aal: "aal1",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.isAdmin)
          .toBe(true)

        expect(result.current.requiresMFA)
          .toBe(true)
      })

      expect(result.current.user?.aal)
        .toBe("aal1")
    })

    it("does not require MFA for AAL2 admin", async () => {
      configureSession({
        role: "ADMIN",
        aal: "aal2",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.isAdmin)
          .toBe(true)
      })

      expect(result.current.user?.aal)
        .toBe("aal2")

      expect(result.current.requiresMFA)
        .toBe(false)
    })
  })

  // ====================================================
  // GROUP F — SESSION REFRESH
  // 1 test
  // ====================================================

  describe("Session refresh", () => {
    it("calls refreshUser and updates the authenticated profile", async () => {
      configureSession({
        nom: "Initial",
      })

      const { result } = await renderAuth()

      await waitFor(() => {
        expect(result.current.user?.nom)
          .toBe("Initial")
      })

      const newSession: Session = {
        ...mockSession,

        access_token: "new-token",
        refresh_token: "new-refresh-token",
      }

      configureSession(
        {
          nom: "Updated",
          prenom: "User",
        },
        newSession
      )

      mockFetch.mockClear()

      mockSupabase.auth.getSession
        .mockClear()

      await act(async () => {
        const refreshedUser =
          await result.current.refreshUser()

        expect(refreshedUser)
          .not.toBeNull()

        expect(refreshedUser?.nom)
          .toBe("Updated")
      })

      expect(
        mockSupabase.auth.getSession
      ).toHaveBeenCalledTimes(1)

      expect(mockFetch)
        .toHaveBeenCalledTimes(1)

      expect(mockFetch)
        .toHaveBeenCalledWith(
          expect.stringContaining(
            "/api/auth/me/"
          ),
          expect.objectContaining({
            headers: expect.objectContaining({
              Authorization:
                "Bearer new-token",
            }),
            cache: "no-store",
          })
        )

      expect(result.current.user?.nom)
        .toBe("Updated")

      expect(
        result.current.session?.access_token
      ).toBe("new-token")

      expect(
        result.current.isAuthenticated
      ).toBe(true)

      expect(result.current.loading)
        .toBe(false)
    })
  })
})
