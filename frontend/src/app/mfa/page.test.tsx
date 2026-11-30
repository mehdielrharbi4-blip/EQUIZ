import {
  screen,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react"

import type {
  Session,
  User,
} from "@supabase/supabase-js"

import { renderWithProviders } from "@/lib/test-utils"
import { getTranslation } from "@/lib/i18n/translations"
import MFAPage from "@/app/mfa/page"

// ------------------------------------------------------
// Next.js navigation
// ------------------------------------------------------

const mockPush = jest.fn()
const mockRefresh = jest.fn()

const mockRouter = {
  push: mockPush,
  refresh: mockRefresh,
  replace: jest.fn(),
  back: jest.fn(),
  prefetch: jest.fn(),
}

jest.mock("next/navigation", () => ({
  useRouter: () => mockRouter,
  usePathname: () => "/mfa",
  useSearchParams: () => new URLSearchParams(),
  redirect: jest.fn(),
}))

// ------------------------------------------------------
// Supabase fixtures
// ------------------------------------------------------

const mockUser: User = {
  id: "11111111-1111-4111-8111-111111111111",
  aud: "authenticated",
  role: "authenticated",
  email: "admin@test.com",
  app_metadata: {},
  user_metadata: {},
  created_at: "2026-01-01T00:00:00Z",
}

const sessionAal1: Session = {
  access_token: "test-token-aal1",
  refresh_token: "test-refresh-aal1",
  token_type: "bearer",
  expires_in: 3600,
  user: mockUser,
}

const sessionAal2: Session = {
  ...sessionAal1,
  access_token: "test-token-aal2",
  refresh_token: "test-refresh-aal2",
}

const totpFactor = {
  id: "factor-1",
  factor_type: "totp",
  status: "verified",
  friendly_name: "Test authenticator",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
}

const validFactors = {
  data: {
    all: [totpFactor],
    totp: [totpFactor],
    phone: [],
  },
  error: null,
}

const emptyFactors = {
  data: {
    all: [],
    totp: [],
    phone: [],
  },
  error: null,
}

const verificationSuccess = {
  data: sessionAal2,
  error: null,
}

const verificationFailure = {
  data: null,
  error: {
    message: "Invalid TOTP code",
  },
}

// ------------------------------------------------------
// Stable Supabase mock
// ------------------------------------------------------

const mockGetSession = jest.fn()
const mockListFactors = jest.fn()
const mockChallenge = jest.fn()
const mockVerify = jest.fn()

const mockSupabaseClient = {
  auth: {
    getSession: mockGetSession,

    onAuthStateChange: jest.fn(() => ({
      data: {
        subscription: {
          unsubscribe: jest.fn(),
        },
      },
    })),

    signOut: jest.fn(async () => ({
      error: null,
    })),

    mfa: {
      listFactors: mockListFactors,
      challenge: mockChallenge,
      verify: mockVerify,
    },
  },
}

jest.mock("@/lib/supabase/client", () => ({
  createClient: () => mockSupabaseClient,
}))

// ------------------------------------------------------
// Django profiles
// ------------------------------------------------------

const profileAal1 = {
  id: "22222222-2222-4222-8222-222222222222",
  nom: "Test",
  prenom: "Admin",
  email: "admin@test.com",
  role: "ADMIN",
  statut: "ACTIF",
  langue_interface: "FR",
  theme_interface: "CLAIR",
  aal: "aal1",
  mfa_required: true,
}

const profileAal2 = {
  ...profileAal1,
  aal: "aal2",
  mfa_required: false,
}

function profileResponse(profile: typeof profileAal1) {
  return {
    ok: true,
    status: 200,
    json: async () => profile,
  }
}

const mockFetch = jest.fn()
global.fetch = mockFetch

// ------------------------------------------------------
// Test isolation
// ------------------------------------------------------

beforeEach(() => {
  jest.clearAllMocks()

  mockGetSession.mockReset()
  mockListFactors.mockReset()
  mockChallenge.mockReset()
  mockVerify.mockReset()
  mockFetch.mockReset()

  mockGetSession.mockResolvedValue({
    data: {
      session: sessionAal1,
    },
    error: null,
  })

  mockListFactors.mockResolvedValue(validFactors)

  mockChallenge.mockResolvedValue({
    data: {
      id: "challenge-123",
      type: "totp",
      expires_at: 2000000000,
    },
    error: null,
  })

  mockVerify.mockImplementation(async () => {
    mockGetSession.mockResolvedValue({
      data: {
        session: sessionAal2,
      },
      error: null,
    })

    return verificationSuccess
  })

  mockFetch.mockImplementation(async (_url: string, options: RequestInit) => {
    const token = new Headers(options.headers).get("Authorization")
    if (token === "Bearer test-token-aal2") return profileResponse(profileAal2)
    if (token === "Bearer test-token-aal1") return profileResponse(profileAal1)
    throw new Error("Unexpected token in MFA test")
  })
})

// ------------------------------------------------------
// Helpers
// ------------------------------------------------------

const submitLabel = getTranslation(
  "fr",
  "auth.mfa_submit"
)

const codeLabel = getTranslation(
  "fr",
  "auth.mfa_code"
)

async function renderMFA() {
  renderWithProviders(<MFAPage />, {
    initialLocale: "fr",
  })

  const button = await screen.findByRole("button", {
    name: submitLabel,
  })

  await waitFor(() => {
    expect(button).toBeEnabled()
  })

  return button
}

function getCodeInput() {
  return screen.getByLabelText(codeLabel, {
    selector: "input",
  })
}

function enterCode(code = "123456") {
  fireEvent.change(getCodeInput(), {
    target: {
      value: code,
    },
  })
}

// ------------------------------------------------------
// MFA tests
// ------------------------------------------------------

describe("MFA Page", () => {
  it("denies verification without a session", async () => {
    mockGetSession.mockResolvedValue({
      data: {
        session: null,
      },
      error: null,
    })

    renderWithProviders(<MFAPage />)

    expect(
      await screen.findByRole("alert")
    ).toHaveTextContent(
      "Connectez-vous pour continuer"
    )

    expect(mockListFactors).not.toHaveBeenCalled()
    expect(mockChallenge).not.toHaveBeenCalled()
    expect(mockPush).not.toHaveBeenCalled()
  })

  it("denies verification for a student", async () => {
    mockFetch.mockReset()

    mockFetch.mockResolvedValue(
      profileResponse({
        ...profileAal1,
        role: "STUDENT",
        mfa_required: false,
      })
    )

    renderWithProviders(<MFAPage />)

    expect(
      await screen.findByText("Accès non autorisé.")
    ).toBeInTheDocument()

    expect(mockChallenge).not.toHaveBeenCalled()
    expect(mockPush).not.toHaveBeenCalled()
  })

  it("shows a configuration warning without factors", async () => {
    mockListFactors.mockResolvedValue(emptyFactors)

    renderWithProviders(<MFAPage />)

    expect(
      await screen.findByText(/MFA non configuré/i)
    ).toBeInTheDocument()

    expect(
      screen.queryByRole("button", {
        name: submitLabel,
      })
    ).not.toBeInTheDocument()

    expect(mockChallenge).not.toHaveBeenCalled()
  })

  it("ignores unverified and non-TOTP factors", async () => {
    mockListFactors.mockResolvedValue({
      data: {
        all: [
          {
            ...totpFactor,
            status: "unverified",
          },
          {
            ...totpFactor,
            id: "phone-factor",
            factor_type: "phone",
          },
        ],
        totp: [],
        phone: [],
      },
      error: null,
    })

    renderWithProviders(<MFAPage />)

    expect(
      await screen.findByText(/MFA non configuré/i)
    ).toBeInTheDocument()

    expect(mockChallenge).not.toHaveBeenCalled()
  })

  it("handles failure while loading factors", async () => {
    mockListFactors.mockResolvedValue({
      data: null,
      error: {
        message: "Network error",
      },
    })

    renderWithProviders(<MFAPage />)

    expect(
      await screen.findByText(
        "Impossible de charger les facteurs MFA."
      )
    ).toBeInTheDocument()

    expect(mockChallenge).not.toHaveBeenCalled()
    expect(mockPush).not.toHaveBeenCalled()
  })

  it("renders the TOTP verification form", async () => {
    const button = await renderMFA()

    expect(
      screen.getByText(
        "Application d'authentification"
      )
    ).toBeInTheDocument()

    expect(getCodeInput()).toBeEnabled()
    expect(button).toBeEnabled()

    expect(
      screen.queryByText(/codes de secours/i)
    ).not.toBeInTheDocument()
  })

  it("rejects an incomplete code", async () => {
    const button = await renderMFA()

    enterCode("123")
    fireEvent.click(button)

    expect(
      await screen.findByRole("alert")
    ).toHaveTextContent(
      "Le code doit contenir six chiffres."
    )

    expect(mockChallenge).not.toHaveBeenCalled()
    expect(mockVerify).not.toHaveBeenCalled()
    expect(mockPush).not.toHaveBeenCalled()
  })

  it("verifies TOTP and requires Django AAL2 confirmation", async () => {
    const button = await renderMFA()

    enterCode()
    fireEvent.click(button)

    await waitFor(() => {
      expect(mockChallenge).toHaveBeenCalledTimes(1)

      expect(mockChallenge).toHaveBeenCalledWith({
        factorId: "factor-1",
      })

      expect(mockVerify).toHaveBeenCalledTimes(1)

      expect(mockVerify).toHaveBeenCalledWith({
        factorId: "factor-1",
        challengeId: "challenge-123",
        code: "123456",
      })

      expect(mockFetch).toHaveBeenLastCalledWith(
        expect.stringMatching(/\/api\/auth\/me\/$/),
        expect.objectContaining({
          headers: expect.objectContaining({
            Authorization: "Bearer test-token-aal2",
          }),
          cache: "no-store",
        })
      )

      expect(mockPush).toHaveBeenCalledWith("/admin")
      expect(mockRefresh).toHaveBeenCalled()
    })
  })

  it("rejects an invalid TOTP code", async () => {
    mockVerify.mockResolvedValueOnce(
      verificationFailure
    )

    const button = await renderMFA()

    enterCode("999999")
    fireEvent.click(button)

    expect(
      await screen.findByRole("alert")
    ).toHaveTextContent(
      getTranslation(
        "fr",
        "auth.invalid_credentials"
      )
    )

    expect(mockVerify).toHaveBeenCalledTimes(1)
    expect(mockPush).not.toHaveBeenCalled()

    await waitFor(() => {
      expect(button).toBeEnabled()
    })
  })

  it("handles a network failure during challenge", async () => {
    mockChallenge.mockRejectedValueOnce(
      new Error("Network error")
    )

    const button = await renderMFA()

    enterCode()
    fireEvent.click(button)

    expect(
      await screen.findByRole("alert")
    ).toHaveTextContent(
      "Impossible de vérifier le code MFA."
    )

    expect(mockVerify).not.toHaveBeenCalled()
    expect(mockPush).not.toHaveBeenCalled()
    expect(button).toBeEnabled()
  })

  it("does not redirect when Django still reports AAL1", async () => {
    mockFetch.mockReset()

    mockFetch.mockResolvedValue(
      profileResponse(profileAal1)
    )

    const button = await renderMFA()

    enterCode()
    fireEvent.click(button)

    expect(
      await screen.findByText(
        "Le niveau AAL2 n'a pas été confirmé."
      )
    ).toBeInTheDocument()

    expect(mockVerify).toHaveBeenCalledTimes(1)
    expect(mockPush).not.toHaveBeenCalled()
    expect(mockRefresh).not.toHaveBeenCalled()
  })

  it("disables the form during verification", async () => {
    let resolveVerification!: (
      result: typeof verificationFailure
    ) => void

    const pendingVerification =
      new Promise<typeof verificationFailure>(
        (resolve) => {
          resolveVerification = resolve
        }
      )

    mockVerify.mockReturnValueOnce(
      pendingVerification
    )

    const button = await renderMFA()

    enterCode()
    fireEvent.click(button)

    try {
      await waitFor(() => {
        expect(mockVerify).toHaveBeenCalled()
      })

      expect(
        screen.getByRole("button", {
          name: getTranslation(
            "fr",
            "auth.mfa_pending"
          ),
        })
      ).toBeDisabled()

      expect(getCodeInput()).toBeDisabled()
      expect(mockPush).not.toHaveBeenCalled()
    } finally {
      await act(async () => {
        resolveVerification(verificationFailure)
      })
    }

    await waitFor(() => {
      expect(button).toBeEnabled()
    })
  })
})
