export interface CustomerOrder {
  order_id: string;
  status: string;
  total: string;
}

export interface Customer {
  email: string;
  name: string;
  orders: CustomerOrder[];
}

export interface LlmStatus {
  ok: boolean;
  provider?: string;
  model?: string;
  fallbacks?: string[];
  error?: string;
  servers: Record<string, string>;
  agents?: {
    triage: string;
    checker: string;
  };
}

export interface ChatTurnMessage {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  meta?: string;
  error?: boolean;
}

export interface TimelineItem {
  id: string;
  type: "stage" | "triage" | "thinking" | "tool" | "check" | "revise" | "error";
  label: string;
  detail?: string;
  server?: string;
  status?: "running" | "done" | "warn";
  elapsedMs?: number;
}

export interface KnowledgePassage {
  source: string;
  heading: string;
  content: string;
  score?: number;
}

export type SseEvent =
  | { type: "start" }
  | { type: "stage"; agent: "triage" | "policy" | "checker" }
  | {
      type: "triage";
      intent: string;
      order_id?: string | null;
      urgency?: string;
      summary?: string;
      source?: string;
    }
  | { type: "thinking"; step: number }
  | {
      type: "tool_start";
      id?: string;
      tool: string;
      server?: string;
      arguments?: Record<string, unknown>;
    }
  | {
      type: "tool_end";
      id?: string;
      tool: string;
      server?: string;
      arguments?: Record<string, unknown>;
      result?: Record<string, unknown>;
      elapsed_ms?: number;
    }
  | { type: "check"; stage: string; approved: boolean; problems?: unknown[] }
  | { type: "revise"; problems?: unknown[] }
  | { type: "llm_error"; message: string }
  | {
      type: "reply";
      text: string;
      stopped: string;
      steps: number;
      error?: string | null;
      revised?: boolean;
      model?: string;
      elapsed_ms?: number;
    }
  | { type: "error"; message: string };

export interface DbTableSummary {
  name: string;
  label: string;
  about: string;
  total: number;
  changed: number;
}

export interface DbSummaryResponse {
  reset_at: string | null;
  gateway_mode: string | null;
  demo_customers: string[];
  tables: DbTableSummary[];
}

export interface DbTableRowsResponse {
  table: string;
  label: string;
  about: string;
  columns: string[];
  rows: Array<Record<string, unknown> & { _changed?: boolean }>;
  total: number;
  shown: number;
  scope: string;
}
