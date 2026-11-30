import "@testing-library/jest-dom"
import { TextEncoder, TextDecoder } from "util"
import React from "react"
import { jest } from "@jest/globals"

// Polyfills for Next.js
global.TextEncoder = TextEncoder
global.TextDecoder = TextDecoder as unknown as typeof global.TextDecoder

// Mock window.matchMedia for jsdom
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: jest.fn().mockImplementation(query => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: jest.fn(),
    removeListener: jest.fn(),
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    dispatchEvent: jest.fn(),
  })),
})

// Mock next/navigation
jest.mock("next/navigation", () => ({
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
    refresh: jest.fn(),
    back: jest.fn(),
    prefetch: jest.fn(),
  }),
  usePathname: () => "/",
  useSearchParams: () => ({
    get: jest.fn(),
  }),
  redirect: jest.fn(),
}))

// Mock next/image
jest.mock("next/image", () => ({
  __esModule: true,
  default: (props: React.ComponentProps<"img">) => React.createElement("img", props),
}))

// Mock @supabase/ssr
jest.mock("@supabase/ssr", () => ({
  createBrowserClient: jest.fn(() => ({
    auth: {
      getSession: jest.fn(async () => ({ data: { session: null }, error: null })),
      onAuthStateChange: jest.fn().mockReturnValue({ data: { subscription: { unsubscribe: jest.fn() } } }),
      signInWithPassword: jest.fn(async () => ({ data: { user: null, session: null }, error: null })),
      signOut: jest.fn(async () => ({ error: null })),
      mfa: {
        listFactors: jest.fn(async () => ({ data: { all: [] }, error: null })),
        challenge: jest.fn(async () => ({ data: { id: "test" }, error: null })),
        verify: jest.fn(async () => ({ error: null })),
      },
    },
  })),
  createServerClient: jest.fn(() => ({
    auth: {
      getSession: jest.fn(async () => ({ data: { session: null }, error: null })),
      signOut: jest.fn(async () => ({ error: null })),
    },
  })),
}))

// Mock @supabase/supabase-js
jest.mock("@supabase/supabase-js", () => ({
  createClient: jest.fn(() => ({
    auth: {
      getSession: jest.fn(async () => ({ data: { session: null }, error: null })),
      onAuthStateChange: jest.fn().mockReturnValue({ data: { subscription: { unsubscribe: jest.fn() } } }),
      signInWithPassword: jest.fn(async () => ({ data: { user: null, session: null }, error: null })),
      signOut: jest.fn(async () => ({ error: null })),
      mfa: {
        listFactors: jest.fn(async () => ({ data: { all: [] }, error: null })),
        challenge: jest.fn(async () => ({ data: { id: "test" }, error: null })),
        verify: jest.fn(async () => ({ error: null })),
      },
    },
    // For any direct usage of supabase from supabase-js
    from: jest.fn().mockReturnThis(),
    select: jest.fn().mockReturnThis(),
    eq: jest.fn().mockReturnThis(),
    single: jest.fn(async () => ({ data: null, error: null })),
  })),
}))

// Mock environment variables
process.env.NEXT_PUBLIC_SUPABASE_URL = "https://test.supabase.co"
process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = "test-key"
process.env.NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"

// Polyfill fetch for Jest environment
const mockFetchResponse = {
  ok: true,
  json: () => Promise.resolve({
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
  }),
}
global.fetch = jest.fn(() => Promise.resolve(mockFetchResponse)) as unknown as typeof global.fetch

// Suppress console.error in tests unless explicitly testing errors
const originalError = console.error
beforeAll(() => {
  console.error = (...args) => {
    if (args[0]?.includes?.("Warning: ReactDOM.render is no longer supported")) return
    if (args[0]?.includes?.("act(...)")) return
    originalError.call(console, ...args)
  }
})

afterAll(() => {
  console.error = originalError
})
