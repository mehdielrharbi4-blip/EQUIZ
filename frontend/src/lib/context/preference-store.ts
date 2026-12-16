// Browser preferences only: no server write and no identity/permission data.
export function createPreferenceStore<T extends string>(
  key: string, fallback: T, valid: (value: string) => value is T,
) {
  let memory: T | undefined
  const listeners = new Set<() => void>()
  const notify = () => listeners.forEach(listener => listener())
  function getSnapshot(): T {
    if (typeof window === "undefined") return fallback
    if (memory !== undefined) return memory
    try {
      const value = window.localStorage.getItem(key)
      return value !== null && valid(value) ? value : fallback
    } catch {
      return fallback
    }
  }
  function subscribe(listener: () => void) {
    listeners.add(listener)
    function onStorage(event: StorageEvent) {
      if (event.key === key || event.key === null) {
        memory = undefined
        listener()
      }
    }
    window.addEventListener("storage", onStorage)
    return () => {
      listeners.delete(listener)
      window.removeEventListener("storage", onStorage)
    }
  }
  function set(value: T) {
    if (!valid(value)) return
    try {
      window.localStorage.setItem(key, value)
      memory = undefined
    } catch {
      memory = value
    }
    notify()
  }
  return { getSnapshot, subscribe, set, getServerSnapshot: () => fallback }
}
