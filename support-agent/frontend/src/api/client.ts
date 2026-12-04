import type {
  Customer,
  DbSummaryResponse,
  DbTableRowsResponse,
  LlmStatus,
  SseEvent,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getLlmStatus: () => requestJson<LlmStatus>("/api/llm"),
  getCustomers: () => requestJson<Customer[]>("/api/customers"),
  startChat: (email: string) =>
    requestJson<{ session_id: string; email: string }>("/api/chat/start", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  getDbSummary: () => requestJson<DbSummaryResponse>("/api/db"),
  getDbTable: (table: string, params: { q: string; scope: string; changed: boolean }) => {
    const search = new URLSearchParams({
      q: params.q,
      scope: params.scope,
      changed: String(params.changed),
    });
    return requestJson<DbTableRowsResponse>(`/api/db/${table}?${search.toString()}`);
  },
  resetDemoData: () =>
    requestJson<{ success: boolean; elapsed_ms: number }>("/api/reset", { method: "POST" }),
};

export async function streamChatMessage(
  sessionId: string,
  message: string,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
    signal,
  });
  if (!res.ok || !res.body) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `Stream failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";
    for (const chunk of chunks) {
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6).trim();
        if (!payload) continue;
        onEvent(JSON.parse(payload) as SseEvent);
      }
    }
  }
}
