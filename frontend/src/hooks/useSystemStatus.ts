import { useCallback, useState } from "react";
import { api } from "../api/client";
import type { LlmStatus } from "../types/api";

export function useSystemStatus() {
  const [status, setStatus] = useState<LlmStatus | null>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.getLlmStatus();
      setStatus(data);
    } catch {
      setStatus({ ok: false, error: "Backend unreachable", servers: {} });
    }
  }, []);

  return { status, refresh };
}
