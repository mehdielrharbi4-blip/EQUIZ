import {
  screen,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react"

import type { Session, User } from "@supabase/supabase-js"
import { renderWithProviders } from "@/lib/test-utils"
import { getTranslation } from "@/lib/i18n/translations"
import type { Locale } from "@/lib/i18n/translations"
import LoginPage from "@/app/login/page"

// ======================================================
// 1. Stable Next.js navigation mock
// ======================================================

const mockPush = jest.fn()
const mockRefresh = jest.fn()
const mockReplaceSessionPage = jest.fn()
jest.mock("@/lib/context/session-navigation", () => ({ replaceSessionPage: (path: string) => mockReplaceSessionPage(path) }))

const mockRouter = {
  push: mockPush,
  refresh: mockRefresh,
  replace: jest.fn(),
  back: jest.fn(),
  prefetch: jest.fn(),
}

const mockSearchParams = new URLSearchParams()

jest.mock("next/navigation", () => ({
  useRouter: () => mockRouter,
  usePathname: () => "/login",
  useSearchParams: () => mockSearchParams,
  redirect: jest.fn(),
}))

// ======================================================
// 2. Supabase test fixtures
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

type LoginResult =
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

const successfulLogin: LoginResult = {
  data: {
    user: mockUser,
    session: mockSession,
  },
  error: null,
}

const failedLogin: LoginResult = {
  data: {
    user: null,
    session: null,
  },
  error: {
    message: "Invalid login credentials",
  },
}

// ======================================================
// 3. Stable Supabase client mock
// ======================================================

const mockSignInWithPassword = jest.fn(
  async (credentials: { email: string; password: string }): Promise<LoginResult> => {
    void credentials
    return failedLogin
  }
)

const mockGetSession = jest.fn(async () => ({
  data: { session: null },
  error: null,
}))

const mockUnsubscribe = jest.fn()

const mockSupabaseClient = {
  auth: {
    getSession: mockGetSession,
    signInWithPassword: mockSignInWithPassword,

    signOut: jest.fn(async () => ({
      error: null,
    })),

    onAuthStateChange: jest.fn(() => ({
      data: {
        subscription: {
          unsubscribe: mockUnsubscribe,
        },
      },
    })),
  },
}

jest.mock("@/lib/supabase/client", () => ({
  createClient: () => mockSupabaseClient,
}))

// ======================================================
// 4. Django profile mock
// ======================================================

const mockProfile = {
  id: "22222222-2222-4222-8222-222222222222",
  nom: "Test",
  prenom: "User",
  email: "test@test.com",
  role: "STUDENT",
  statut: "ACTIF",
  langue_interface: "FR",
  theme_interface: "CLAIR",
  aal: "aal1",

}

const mockFetchResponse = {
  ok: true,
  status: 200,
  json: async () => mockProfile,
}

const mockFetch = jest.fn()
global.fetch = mockFetch

beforeEach(() => {
  jest.clearAllMocks()
  mockSearchParams.delete("redirect")
  mockSearchParams.delete("role")

  mockSignInWithPassword.mockReset()
  mockSignInWithPassword.mockResolvedValue(failedLogin)

  mockFetch.mockReset()
  mockFetch.mockResolvedValue(mockFetchResponse)
})

// ======================================================
// 5. Helpers
// ======================================================

async function renderLogin(locale: Locale = "fr") {
  renderWithProviders(<LoginPage />, {
    initialLocale: locale,
  })

  const button = await screen.findByRole("button", {
    name: getTranslation(
      locale,
      "auth.secure_sign_in"
    ),
  })

  await waitFor(() => {
    expect(button).toBeEnabled()
  })

  return button
}

function getPasswordInput() {
  return screen.getByLabelText(/^mot de passe$/i, {
    selector: "input",
  })
}

function fillCredentials(password = "password123") {
  fireEvent.change(
    screen.getByLabelText(/email/i),
    {
      target: { value: "test@test.com" },
    }
  )

  fireEvent.change(getPasswordInput(), {
    target: { value: password },
  })
}

// ======================================================
// 6. Login tests
// ======================================================

describe("Login Page", () => {
  it("renders login form with email and password fields", async () => {
    const submitButton = await renderLogin()

    expect(
      screen.getByLabelText(/email/i)
    ).toBeEnabled()

    expect(getPasswordInput()).toBeEnabled()
    expect(submitButton).toBeEnabled()
  })

  it("renders role selection tabs", async () => {
    await renderLogin()

    expect(
      screen.getByRole("tab", {
        name: /étudiant/i,
      })
    ).toBeInTheDocument()

    expect(
      screen.getByRole("tab", {
        name: /enseignant/i,
      })
    ).toBeInTheDocument()

    expect(
      screen.getByRole("tab", {
        name: /administrateur/i,
      })
    ).toBeInTheDocument()
  })

  it("shows password visibility toggle", async () => {
    await renderLogin()

    const passwordInput = getPasswordInput()

    expect(passwordInput).toHaveAttribute(
      "type",
      "password"
    )

    fireEvent.click(
      screen.getByRole("button", {
        name: /afficher le mot de passe/i,
      })
    )

    expect(passwordInput).toHaveAttribute(
      "type",
      "text"
    )
  })

  it("keeps login limited to credentials without recovery or inactive remember controls", async () => {
    await renderLogin()
    expect(screen.queryByText(/mot de passe oublié/i)).not.toBeInTheDocument()
    expect(screen.queryByRole("checkbox", { name: /se souvenir/i })).not.toBeInTheDocument()
    expect(screen.queryByRole("link", { name: /mot de passe oublié/i })).not.toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /mot de passe oublié/i })).not.toBeInTheDocument()
  })

  it("calls signInWithPassword on form submit", async () => {
    mockSignInWithPassword.mockResolvedValueOnce(
      successfulLogin
    )

    const submitButton = await renderLogin()

    fillCredentials()
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(
        mockSignInWithPassword
      ).toHaveBeenCalledTimes(1)

      expect(
        mockSignInWithPassword
      ).toHaveBeenCalledWith({
        email: "test@test.com",
        password: "password123",
      })

      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/auth\/me\/\?expected_role=STUDENT$/),
        expect.objectContaining({
          headers: expect.objectContaining({
            Authorization:
              "Bearer test-access-token",
          }),
          cache: "no-store",
        })
      )

      expect(mockReplaceSessionPage).toHaveBeenCalledWith("/")
      expect(mockRefresh).not.toHaveBeenCalled()
      expect(screen.getByLabelText(/email institutionnel/i)).toHaveValue("")
      expect(getPasswordInput()).toHaveValue("")
      expect(submitButton).toBeEnabled()
    })
  })

  it("displays error on invalid credentials", async () => {
    const submitButton = await renderLogin()

    fillCredentials("wrong")
    fireEvent.click(submitButton)

    const alert = await screen.findByRole("alert")

    expect(alert).toHaveTextContent(
      getTranslation(
        "fr",
        "auth.invalid_credentials"
      )
    )

    expect(mockSignInWithPassword).toHaveBeenCalled()
    expect(mockFetch).not.toHaveBeenCalled()
    expect(mockReplaceSessionPage).not.toHaveBeenCalled()

    expect(submitButton).toBeEnabled()
  })

  it("never exposes phone-related provider errors in institutional login", async () => {
    mockSignInWithPassword.mockResolvedValueOnce({data:{user:null,session:null},error:{message:"Invalid email or phone"}})
    const submitButton = await renderLogin()
    fillCredentials("wrong")
    fireEvent.click(submitButton)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent(getTranslation("fr","auth.invalid_credentials"))
    expect(alert).not.toHaveTextContent(/phone|téléphone/i)
  })

  it("shows loading state during sign in", async () => {
    let resolveLogin!: (result: LoginResult) => void

    const pendingLogin = new Promise<LoginResult>(
      (resolve) => {
        resolveLogin = resolve
      }
    )

    mockSignInWithPassword.mockReturnValueOnce(
      pendingLogin
    )

    const submitButton = await renderLogin()

    fillCredentials()
    fireEvent.click(submitButton)

    try {
      const loadingButton = await screen.findByRole(
        "button",
        {
          name: getTranslation(
            "fr",
            "auth.signing_in"
          ),
        }
      )

      expect(loadingButton).toBeDisabled()
      expect(getPasswordInput()).toBeDisabled()
    } finally {
      await act(async () => {
        resolveLogin(failedLogin)
      })
    }

    await waitFor(() => {
      expect(
        screen.getByRole("button", {
          name: getTranslation(
            "fr",
            "auth.secure_sign_in"
          ),
        })
      ).toBeEnabled()
    })
  })

  it("keeps French and LTR for an obsolete Arabic preference", async () => {
    await renderLogin("ar")

    expect(
      screen.getByRole("heading", {
        name: "E-QUIZ",
      }).closest("[dir]")
    ).toHaveAttribute("dir", "ltr")

    expect(
      screen.getByLabelText("Mot de passe", {
        selector: "input",
      })
    ).toBeInTheDocument()
  })
  it("selects the initial portal from a valid role query", async () => {
    mockSearchParams.set("role", "TEACHER")
    await renderLogin()
    expect(screen.getByRole("tab", { name: /enseignant/i })).toHaveAttribute("aria-selected", "true")
  })
  it("falls back to student for an invalid role query", async () => {
    mockSearchParams.set("role", "INVALID")
    await renderLogin()
    expect(screen.getByRole("tab", { name: /étudiant/i })).toHaveAttribute("aria-selected", "true")
  })
  it.each(["https://example.invalid", "//example.invalid", "javascript:alert(1)", "/admin", "/logout"])("ignores untrusted redirect %s", async (destination) => {
    mockSearchParams.set("redirect", destination)
    mockSignInWithPassword.mockResolvedValueOnce(successfulLogin)
    const submitButton = await renderLogin()
    fillCredentials()
    fireEvent.click(submitButton)
    await waitFor(() => expect(mockReplaceSessionPage).toHaveBeenCalledWith("/"))
    expect(mockReplaceSessionPage).toHaveBeenCalledTimes(1)
  })

  it("refuses a student account from the teacher portal", async () => {
    mockSearchParams.set("role", "TEACHER")
    mockSignInWithPassword.mockResolvedValueOnce(successfulLogin)
    mockFetch.mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({ code: "LOGIN_ROLE_MISMATCH" }) })
    const submitButton = await renderLogin()
    fillCredentials()
    fireEvent.click(submitButton)
    await waitFor(() => expect(mockSupabaseClient.auth.signOut).toHaveBeenCalledWith({ scope: "local" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Ce compte ne correspond pas")
    expect(mockFetch).toHaveBeenCalledWith(expect.stringMatching(/expected_role=TEACHER$/), expect.any(Object))
    expect(mockReplaceSessionPage).not.toHaveBeenCalled()
  })

})
