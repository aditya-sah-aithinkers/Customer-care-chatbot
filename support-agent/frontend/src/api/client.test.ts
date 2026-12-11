import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, onOperatorAuthLost, operatorToken, streamChatMessage } from "./client";
import type { SseEvent } from "../types/api";

const TOKEN = "op-token-0123456789abcdef0123456789abcdef";

function authHeader(init: RequestInit | undefined): string | null {
  return new Headers(init?.headers).get("Authorization");
}

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

function stubFetch(impl: (...args: Parameters<typeof fetch>) => Promise<Response>) {
  const fetchMock = vi.fn(impl);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("api client", () => {
  it("calls the right URL and returns the parsed JSON", async () => {
    const customers = [{ email: "ada@example.com", name: "Ada" }];
    const fetchMock = stubFetch(async () => jsonResponse(customers));

    await expect(api.getCustomers()).resolves.toEqual(customers);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/customers");
  });

  it("sends a POST with a JSON body for startChat", async () => {
    const fetchMock = stubFetch(async () => jsonResponse({ session_id: "s1", email: "a@b.c" }));

    await api.startChat("a@b.c");

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/chat/start");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ email: "a@b.c" });
  });

  it("throws an error naming the status when a non-OK response has no body", async () => {
    stubFetch(async () => new Response("", { status: 503 }));

    await expect(api.getLlmStatus()).rejects.toThrow("HTTP 503");
  });

  it("throws the server's detail when a non-OK response has a body", async () => {
    stubFetch(async () => new Response("database is down", { status: 500 }));

    await expect(api.getDbSummary()).rejects.toThrow("database is down");
  });

  it("surfaces a network failure instead of swallowing it", async () => {
    stubFetch(async () => {
      throw new TypeError("Failed to fetch");
    });

    await expect(api.resetDemoData()).rejects.toThrow("Failed to fetch");
  });
});

describe("streamChatMessage", () => {
  it("parses each SSE data line into an event", async () => {
    const body = 'data: {"type":"reply","text":"hi"}\n\ndata: {"type":"done"}\n\n';
    stubFetch(async () => new Response(body, { status: 200 }));
    const events: SseEvent[] = [];

    await streamChatMessage("s1", "hello", (event) => events.push(event));

    expect(events.map((event) => event.type)).toEqual(["reply", "done"]);
  });

  it("throws the stream status when the stream request fails", async () => {
    stubFetch(async () => new Response("", { status: 429 }));

    await expect(streamChatMessage("s1", "hello", () => undefined)).rejects.toThrow(
      "Stream failed (429)",
    );
  });

  it("throws an ApiError carrying status 404 and code SESSION_NOT_FOUND", async () => {
    const body = { detail: { code: "SESSION_NOT_FOUND", message: "This conversation has ended." } };
    stubFetch(async () => jsonResponse(body, { status: 404 }));

    const error = await streamChatMessage("gone", "hello", () => undefined).catch((e) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 404, code: "SESSION_NOT_FOUND" });
    expect(error.message).toBe("This conversation has ended.");
  });
});

describe("operator access in the client (NFR3.2, BR2.3)", () => {
  it("calls the status route without a header when no token is given", async () => {
    const fetchMock = stubFetch(async () => jsonResponse({ enabled: true }));

    await expect(api.getOperatorStatus()).resolves.toEqual({ enabled: true });

    expect(fetchMock.mock.calls[0][0]).toBe("/api/operator/status");
    expect(authHeader(fetchMock.mock.calls[0][1])).toBeNull();
  });

  it("sends the Bearer token to the status route when one is given", async () => {
    const fetchMock = stubFetch(async () => jsonResponse({ enabled: true, authorized: true }));

    await api.getOperatorStatus(TOKEN);

    expect(authHeader(fetchMock.mock.calls[0][1])).toBe(`Bearer ${TOKEN}`);
  });

  it("sends the stored token on every operator call", async () => {
    operatorToken.set(TOKEN);
    const fetchMock = stubFetch(async () => jsonResponse({}));

    await api.getDbSummary();
    await api.getDbTable("orders", { q: "", scope: "demo", changed: false });
    await api.resetDemoData();

    for (const [, init] of fetchMock.mock.calls) expect(authHeader(init)).toBe(`Bearer ${TOKEN}`);
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get("Content-Type")).toBe(
      "application/json",
    );
  });

  it("never sends the token on chat or customer calls", async () => {
    operatorToken.set(TOKEN);
    const fetchMock = stubFetch(async () => jsonResponse({ session_id: "s1", servers: {} }));

    await api.getCustomers();
    await api.getLlmStatus();
    await api.startChat("a@b.c");
    stubFetch(async () => new Response("", { status: 200 }));
    await streamChatMessage("s1", "hi", () => undefined).catch(() => undefined);

    for (const [, init] of fetchMock.mock.calls) expect(authHeader(init)).toBeNull();
    const streamInit = vi.mocked(fetch).mock.calls[0][1];
    expect(authHeader(streamInit)).toBeNull();
  });

  it("sends no header on an operator call when no token is stored", async () => {
    const fetchMock = stubFetch(async () => jsonResponse({}));

    await api.getDbSummary();

    expect(authHeader(fetchMock.mock.calls[0][1])).toBeNull();
  });

  it.each([401, 404])("clears the token and tells listeners on a %i", async (status) => {
    operatorToken.set(TOKEN);
    const lost = vi.fn();
    const unsubscribe = onOperatorAuthLost(lost);
    stubFetch(async () => jsonResponse({ detail: "Operator token required." }, { status }));

    await expect(api.getDbSummary()).rejects.toMatchObject({ status });

    expect(operatorToken.get()).toBeNull();
    expect(lost).toHaveBeenCalledTimes(1);
    unsubscribe();
  });

  it("keeps the token on a 5xx or a network error (NFR3.7)", async () => {
    operatorToken.set(TOKEN);
    const lost = vi.fn();
    const unsubscribe = onOperatorAuthLost(lost);

    stubFetch(async () => new Response("down", { status: 503 }));
    await expect(api.resetDemoData()).rejects.toThrow("down");
    stubFetch(async () => {
      throw new TypeError("Failed to fetch");
    });
    await expect(api.getDbSummary()).rejects.toThrow("Failed to fetch");

    expect(operatorToken.get()).toBe(TOKEN);
    expect(lost).not.toHaveBeenCalled();
    unsubscribe();
  });

  it("keeps the token in sessionStorage only", () => {
    operatorToken.set(TOKEN);

    expect(sessionStorage.getItem("morrow.operatorToken")).toBe(TOKEN);
    expect(localStorage.length).toBe(0);
    expect(document.cookie).not.toContain(TOKEN);
    operatorToken.clear();
    expect(sessionStorage.length).toBe(0);
  });
});
