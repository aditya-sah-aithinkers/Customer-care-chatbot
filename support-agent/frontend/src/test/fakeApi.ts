// A fetch stub for page-level tests: answers the routes the chat page calls with fixed data.
import { vi } from "vitest";

export const OPERATOR_TOKEN = "op-token-0123456789abcdef0123456789abcdef";

export const CUSTOMERS = [
  { email: "ada@example.com", name: "Ada", orders: [] },
  { email: "bob@example.com", name: "Bob", orders: [] },
];

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function sseResponse(events: unknown[]): Response {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("");
  return new Response(body, { status: 200 });
}

type Route = (init?: RequestInit) => Response | Promise<Response>;

export function stubBackend(options: { enabled: boolean; routes?: Record<string, Route> }) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const custom = options.routes?.[url];
    if (custom) return custom(init);
    switch (url) {
      case "/api/operator/status": {
        const auth = new Headers(init?.headers).get("Authorization");
        if (!auth) return jsonResponse({ enabled: options.enabled });
        return jsonResponse({
          enabled: options.enabled,
          authorized: options.enabled && auth === `Bearer ${OPERATOR_TOKEN}`,
        });
      }
      case "/api/customers":
        return jsonResponse(CUSTOMERS);
      case "/api/chat/start":
        return jsonResponse({ session_id: crypto.randomUUID(), email: "ada@example.com" });
      case "/api/llm":
        return jsonResponse({ ok: true, model: "test-model", servers: { orders: "up" } });
      case "/api/chat/stream":
        return sseResponse([
          { type: "reply", text: "Returns are accepted within 30 days.", stopped: "end", steps: 1 },
        ]);
      default:
        return jsonResponse({});
    }
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
