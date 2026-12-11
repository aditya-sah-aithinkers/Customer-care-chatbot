import type {
  Customer,
  DbSummaryResponse,
  DbTableRowsResponse,
  LlmStatus,
  OperatorStatus,
  SseEvent,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const OPERATOR_TOKEN_KEY = "morrow.operatorToken";

/** An HTTP error with its status and, when the backend sends one, its `detail.code`. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** The operator token lives in sessionStorage only (cleared when the tab closes). */
export const operatorToken = {
  get: (): string | null => sessionStorage.getItem(OPERATOR_TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(OPERATOR_TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(OPERATOR_TOKEN_KEY),
};

type AuthLostListener = () => void;
const authLostListeners = new Set<AuthLostListener>();

/** Called when an operator call answers 401 or 404 and the token has been cleared. */
export function onOperatorAuthLost(listener: AuthLostListener): () => void {
  authLostListeners.add(listener);
  return () => authLostListeners.delete(listener);
}

async function toApiError(res: Response, fallback: string): Promise<ApiError> {
  const raw = await res.text().catch(() => "");
  let message = raw;
  let code: string | undefined;
  try {
    const detail = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof detail === "string") message = detail;
    else if (detail && typeof detail === "object") {
      const d = detail as { code?: unknown; message?: unknown };
      if (typeof d.code === "string") code = d.code;
      if (typeof d.message === "string") message = d.message;
    }
  } catch {
    // Not JSON: keep the raw text as the message.
  }
  return new ApiError(message || fallback, res.status, code);
}

interface RequestOptions extends RequestInit {
  /** Operator call: sends the stored token; a 401/404 clears it. */
  operator?: boolean;
  /** Explicit Bearer token (the status check during sign-in). */
  bearer?: string;
}

async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { operator, bearer, headers, ...init } = options;
  const merged = new Headers(headers);
  merged.set("Content-Type", "application/json");
  const token = bearer ?? (operator ? operatorToken.get() : null);
  if (token) merged.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers: merged });
  if (!res.ok) {
    const error = await toApiError(res, `HTTP ${res.status}`);
    if (operator && (res.status === 401 || res.status === 404)) {
      operatorToken.clear();
      authLostListeners.forEach((listener) => listener());
    }
    throw error;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getLlmStatus: () => requestJson<LlmStatus>("/api/llm"),
  getCustomers: () => requestJson<Customer[]>("/api/customers"),
  getOperatorStatus: (token?: string) =>
    requestJson<OperatorStatus>("/api/operator/status", { bearer: token }),
  startChat: (email: string) =>
    requestJson<{ session_id: string; email: string }>("/api/chat/start", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  getDbSummary: () => requestJson<DbSummaryResponse>("/api/db", { operator: true }),
  getDbTable: (table: string, params: { q: string; scope: string; changed: boolean }) => {
    const search = new URLSearchParams({
      q: params.q,
      scope: params.scope,
      changed: String(params.changed),
    });
    return requestJson<DbTableRowsResponse>(`/api/db/${table}?${search.toString()}`, {
      operator: true,
    });
  },
  resetDemoData: () =>
    requestJson<{ success: boolean; elapsed_ms: number }>("/api/reset", {
      method: "POST",
      operator: true,
    }),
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
    throw await toApiError(res, `Stream failed (${res.status})`);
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
