/**
 * Returns a safe in-app path for post-login redirects.
 * Anything that is not a plain same-origin path (for example `https://…` or
 * `//evil.example`) falls back to the dashboard, which prevents open redirects.
 */
export function safeNextPath(raw: string | null | undefined, fallback = "/app/dashboard"): string {
  if (!raw) return fallback;
  if (!raw.startsWith("/") || raw.startsWith("//") || raw.includes("\\")) return fallback;
  return raw;
}
