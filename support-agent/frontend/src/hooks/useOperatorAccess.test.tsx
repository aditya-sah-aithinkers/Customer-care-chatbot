import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api, operatorToken } from "../api/client";
import { useOperatorAccess } from "./useOperatorAccess";

const TOKEN = "op-token-0123456789abcdef0123456789abcdef";
const KEY = "morrow.operatorToken";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function authOf(init: RequestInit | undefined) {
  return new Headers(init?.headers).get("Authorization");
}

/** Status route answers: authorized only for TOKEN; other routes answer per `routes`. */
function stubBackend(routes: Record<string, () => Response | Promise<Response>> = {}) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (routes[url]) return routes[url]();
    if (url === "/api/operator/status") {
      const auth = authOf(init);
      if (!auth) return jsonResponse({ enabled: true });
      return jsonResponse({ enabled: true, authorized: auth === `Bearer ${TOKEN}` });
    }
    return jsonResponse({});
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const consoleSpies: Array<ReturnType<typeof vi.spyOn>> = [];

beforeEach(() => {
  for (const method of ["log", "info", "warn", "error", "debug"] as const) {
    consoleSpies.push(vi.spyOn(console, method));
  }
});

afterEach(() => {
  for (const spy of consoleSpies) {
    for (const call of spy.mock.calls) expect(JSON.stringify(call)).not.toContain(TOKEN);
  }
  consoleSpies.length = 0;
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

describe("useOperatorAccess", () => {
  it("asks the status route without a header when no token is stored", async () => {
    const fetchMock = stubBackend();
    const { result } = renderHook(() => useOperatorAccess());

    await waitFor(() => expect(result.current.enabled).toBe(true));

    expect(result.current.authorized).toBe(false);
    expect(authOf(fetchMock.mock.calls[0][1])).toBeNull();
  });

  it("stays in the customer view when operator mode is off", async () => {
    stubBackend({ "/api/operator/status": () => jsonResponse({ enabled: false }) });
    const { result } = renderHook(() => useOperatorAccess());

    await waitFor(() => expect(result.current.ready).toBe(true));

    expect(result.current.enabled).toBe(false);
    expect(result.current.authorized).toBe(false);
  });

  it("stores an accepted token in sessionStorage only (NFR3.1)", async () => {
    stubBackend();
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.ready).toBe(true));

    let accepted = false;
    await act(async () => {
      accepted = await result.current.signIn(TOKEN);
    });

    expect(accepted).toBe(true);
    expect(result.current.authorized).toBe(true);
    expect(sessionStorage.getItem(KEY)).toBe(TOKEN);
    expect(localStorage.length).toBe(0);
    expect(document.cookie).not.toContain(TOKEN);
    expect(window.location.href).not.toContain(TOKEN);
  });

  it("refuses a wrong token, says so, and stores nothing (BR2.2)", async () => {
    stubBackend();
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.ready).toBe(true));

    let accepted = true;
    await act(async () => {
      accepted = await result.current.signIn("wrong-token");
    });

    expect(accepted).toBe(false);
    expect(result.current.authorized).toBe(false);
    expect(result.current.error).toBe("That token was not accepted.");
    expect(sessionStorage.length).toBe(0);
  });

  it("refuses an empty token without calling the server", async () => {
    const fetchMock = stubBackend();
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.ready).toBe(true));

    await act(async () => {
      await result.current.signIn("   ");
    });

    expect(result.current.error).toBe("That token was not accepted.");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("stores nothing and says the check failed when sign-in hits a network error", async () => {
    stubBackend();
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.ready).toBe(true));
    vi.mocked(fetch).mockImplementation(async () => {
      throw new TypeError("Failed to fetch");
    });

    await act(async () => {
      await result.current.signIn(TOKEN);
    });

    expect(result.current.error).toBe("Could not check operator access.");
    expect(sessionStorage.length).toBe(0);
  });

  it("restores the operator view from a stored, still-valid token", async () => {
    sessionStorage.setItem(KEY, TOKEN);
    const fetchMock = stubBackend();
    const { result } = renderHook(() => useOperatorAccess());

    await waitFor(() => expect(result.current.authorized).toBe(true));
    expect(authOf(fetchMock.mock.calls[0][1])).toBe(`Bearer ${TOKEN}`);
  });

  it("clears a stored token the status route no longer accepts (NFR3.4)", async () => {
    sessionStorage.setItem(KEY, "revoked-token");
    stubBackend();
    const { result } = renderHook(() => useOperatorAccess());

    await waitFor(() => expect(result.current.notice).toBe("Operator session ended."));
    expect(result.current.authorized).toBe(false);
    expect(sessionStorage.length).toBe(0);
  });

  it.each([
    ["a 5xx", () => new Response("down", { status: 503 })],
    [
      "a network error",
      () => {
        throw new TypeError("Failed to fetch");
      },
    ],
  ])("keeps a stored token on %s and shows an error (NFR3.7)", async (_label, answer) => {
    sessionStorage.setItem(KEY, TOKEN);
    stubBackend({ "/api/operator/status": answer });
    const { result } = renderHook(() => useOperatorAccess());

    await waitFor(() => expect(result.current.error).toBe("Could not check operator access."));
    expect(sessionStorage.getItem(KEY)).toBe(TOKEN);
  });

  it("returns to the customer view when an operator call answers 401 (BR2.3)", async () => {
    sessionStorage.setItem(KEY, TOKEN);
    stubBackend({ "/api/db": () => jsonResponse({ detail: "Operator token required." }, 401) });
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.authorized).toBe(true));

    await act(async () => {
      await api.getDbSummary().catch(() => undefined);
    });

    expect(result.current.authorized).toBe(false);
    expect(result.current.notice).toBe("Operator session ended.");
    expect(operatorToken.get()).toBeNull();
  });

  it("signs out by clearing the token", async () => {
    sessionStorage.setItem(KEY, TOKEN);
    stubBackend();
    const { result } = renderHook(() => useOperatorAccess());
    await waitFor(() => expect(result.current.authorized).toBe(true));

    act(() => result.current.signOut());

    expect(result.current.authorized).toBe(false);
    expect(sessionStorage.length).toBe(0);
  });
});
