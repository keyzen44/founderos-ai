import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

/** Load a fresh copy of the client so its module-level CSRF state starts empty in each test. */
async function loadClient() {
  vi.resetModules();
  return import("./client");
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

const csrfOk = () => jsonResponse({ data: { csrf_token: "tok-123" } });

describe("API client", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns parsed JSON on success", async () => {
    const { api } = await loadClient();
    fetchMock.mockResolvedValueOnce(jsonResponse({ data: { items: [1] } }));
    await expect(api.get<{ data: { items: number[] } }>("/tasks")).resolves.toEqual({ data: { items: [1] } });
  });

  it("treats an empty successful body as an empty result", async () => {
    const { api } = await loadClient();
    fetchMock.mockResolvedValueOnce(csrfOk()).mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(api.delete("/tasks/1")).resolves.toEqual({});
  });

  it("reports an invalid JSON success body instead of returning an empty object", async () => {
    const { api } = await loadClient();
    fetchMock.mockResolvedValueOnce(new Response("<html>proxy page</html>", { status: 200 }));
    await expect(api.get("/tasks")).rejects.toMatchObject({ code: "INVALID_RESPONSE", status: 200 });
  });

  it("reports a proxy error page with the HTTP status, not a silent success", async () => {
    const { api } = await loadClient();
    fetchMock.mockResolvedValueOnce(new Response("<html>502 Bad Gateway</html>", { status: 502 }));
    await expect(api.get("/tasks")).rejects.toMatchObject({ code: "HTTP_ERROR", status: 502, message: "Request failed with status 502." });
  });

  it("shares one CSRF token request between concurrent unsafe calls", async () => {
    const { api } = await loadClient();
    let releaseCsrf: (r: Response) => void = () => undefined;
    const csrfPending = new Promise<Response>((resolve) => (releaseCsrf = resolve));
    fetchMock.mockImplementation((url: string) => {
      if (url === "/api/v1/auth/csrf") return csrfPending;
      return Promise.resolve(jsonResponse({ data: { ok: true } }));
    });

    const calls = [api.post("/tasks", { title: "a" }), api.post("/tasks", { title: "b" }), api.patch("/tasks/1", { title: "c" })];
    releaseCsrf(csrfOk());
    await Promise.all(calls);

    const csrfCalls = fetchMock.mock.calls.filter(([url]) => url === "/api/v1/auth/csrf");
    expect(csrfCalls).toHaveLength(1);
    const unsafe = fetchMock.mock.calls.filter(([url]) => url !== "/api/v1/auth/csrf");
    expect(unsafe.every(([, init]) => (init as RequestInit).headers && ((init as RequestInit).headers as Record<string, string>)["X-CSRF-Token"] === "tok-123")).toBe(true);
  });

  it("retries once with a fresh token after a CSRF failure", async () => {
    const { api } = await loadClient();
    fetchMock
      .mockResolvedValueOnce(csrfOk())
      .mockResolvedValueOnce(jsonResponse({ error: { code: "CSRF_FAILED", message: "Refresh" } }, 403))
      .mockResolvedValueOnce(jsonResponse({ data: { csrf_token: "tok-new" } }))
      .mockResolvedValueOnce(jsonResponse({ data: { ok: true } }));
    await expect(api.post("/tasks", { title: "x" })).resolves.toEqual({ data: { ok: true } });
  });

  it("keeps the server's message and field details on a validation error", async () => {
    const { api } = await loadClient();
    fetchMock.mockResolvedValueOnce(csrfOk()).mockResolvedValueOnce(
      jsonResponse(
        { error: { code: "VALIDATION_ERROR", message: "Some details are missing for this email.", details: [{ field: "topic", message: "Topic is required." }] } },
        422,
      ),
    );
    await expect(api.post("/emails", { kind: "follow_up" })).rejects.toMatchObject({
      code: "VALIDATION_ERROR",
      status: 422,
      message: "Some details are missing for this email.",
      details: [{ field: "topic", message: "Topic is required." }],
    });
  });
});
