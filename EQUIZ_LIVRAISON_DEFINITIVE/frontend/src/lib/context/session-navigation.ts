// Full document navigation discards cached React and Next.js state.
export function replaceSessionPage(path: "/" | "/login") {
  window.location.replace(path)
}
