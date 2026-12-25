const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"

export async function chapterApi<T>(token: string, path: string, options: { signal?: AbortSignal; method?: string; body?: unknown } = {}): Promise<T> {
  const { body, signal, method = body === undefined ? "GET" : "POST" } = options
  const multipart = body instanceof FormData
  const response = await fetch(base + path, {
    method, signal, cache: "no-store", redirect: "error",
    headers: { Authorization: `Bearer ${token}`, ...(body === undefined || multipart ? {} : { "Content-Type": "application/json" }) },
    body: multipart ? body : body === undefined ? undefined : JSON.stringify(body),
  })
  if (response.status === 204) return null as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const message = data?.message ?? data?.detail
    const text = Array.isArray(message) ? message.filter(item => typeof item === "string").join(" ") : message
    const fieldErrors = data && Object.entries(data)
      .filter(([key]) => key !== "code")
      .flatMap(([key, value]) => Array.isArray(value) && value.every(item => typeof item === "string") ? [`${key} : ${value.join(" ")}`] : [])
    throw Error((typeof text === "string" && text) || fieldErrors?.join(" ") || "Opération impossible. Vérifiez votre sélection et réessayez.")
  }
  return data as T
}

export type Page<T> = { results: T[]; has_next: boolean; page: number }
export async function chapterPages<T>(token: string, path: string, signal?: AbortSignal): Promise<T[]> {
  const rows: T[] = []
  for (let page = 1; page <= 1000; page++) {
    const result = await chapterApi<Page<T>>(token, `${path}${path.includes("?") ? "&" : "?"}page=${page}`, { signal })
    rows.push(...result.results)
    if (!result.has_next) return rows
  }
  throw Error("Trop de résultats pour cette sélection.")
}
