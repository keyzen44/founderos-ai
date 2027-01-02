/**
 * Typed API client.
 *
 * - All calls go through the Vite dev proxy (`/api`), so the browser never targets
 *   localhost directly and the session cookie is same-origin.
 * - Unsafe methods send the CSRF token from `GET /auth/csrf` in `X-CSRF-Token`.
 *   If the server reports a CSRF failure, the token is refreshed and the request
 *   is retried once.
 */

export class ApiError extends Error {
  code: string;
  status: number;
  details: Array<{ field?: string; message?: string; [key: string]: unknown }>;

  constructor(status: number, code: string, message: string, details: ApiError["details"] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type Body = Record<string, unknown> | unknown[] | FormData | undefined;

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null; // one token request at a time, shared by concurrent callers

function toApiError(status: number, parsed: unknown): ApiError {
  const env = (parsed as { error?: { code?: string; message?: string; details?: ApiError["details"] } })?.error;
  return new ApiError(
    status,
    env?.code ?? "HTTP_ERROR",
    env?.message ?? `Request failed with status ${status}.`,
    env?.details ?? [],
  );
}

interface ParsedBody {
  value: unknown;
  valid: boolean;
}

/** An empty body is valid (for example 204). Anything else must be JSON; a proxy's HTML page is not. */
function parseText(text: string): ParsedBody {
  if (!text) return { value: {}, valid: true };
  try {
    return { value: JSON.parse(text), valid: true };
  } catch {
    return { value: {}, valid: false };
  }
}

/** Error for a failed response. The server's error envelope wins; anything else gets a generic message. */
function bodyError(response: Response, body: ParsedBody): ApiError {
  if (body.valid && (body.value as { error?: unknown })?.error) return toApiError(response.status, body.value);
  if (!response.ok) return new ApiError(response.status, "HTTP_ERROR", `Request failed with status ${response.status}.`);
  return new ApiError(response.status, "INVALID_RESPONSE", "The server sent an unexpected response. Please try again.");
}

async function fetchCsrfToken(): Promise<string> {
  if (!csrfRequest) {
    csrfRequest = (async () => {
      try {
        const response = await fetch("/api/v1/auth/csrf", { credentials: "include" });
        const body = parseText(await response.text());
        if (!response.ok || !body.valid) throw bodyError(response, body);
        csrfToken = (body.value as { data: { csrf_token: string } }).data.csrf_token;
        return csrfToken;
      } finally {
        csrfRequest = null;
      }
    })();
  }
  return csrfRequest;
}

async function request<T>(method: string, path: string, body?: Body, allowRetry = true): Promise<T> {
  const headers: Record<string, string> = {};
  // FormData (file uploads) sets its own multipart Content-Type; everything else is JSON.
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (!SAFE_METHODS.has(method)) {
    headers["X-CSRF-Token"] = csrfToken ?? (await fetchCsrfToken());
  }

  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "include",
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check your connection and try again.");
  }

  const parsed = parseText(await response.text());

  if (response.status === 403 && !SAFE_METHODS.has(method) && allowRetry) {
    if ((parsed.value as { error?: { code?: string } })?.error?.code === "CSRF_FAILED") {
      csrfToken = null;
      return request<T>(method, path, body, false);
    }
  }

  if (!response.ok || !parsed.valid) throw bodyError(response, parsed);
  return parsed.value as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: Body) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body?: Body) => request<T>("PUT", path, body ?? {}),
  patch: <T>(path: string, body?: Body) => request<T>("PATCH", path, body ?? {}),
  delete: <T>(path: string) => request<T>("DELETE", path),
};

export interface HealthResponse {
  data: {
    status: string;
    app: string;
    version: string;
    environment: string;
  };
}
