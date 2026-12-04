import { useCallback, useRef, useState } from "react";
import { api, streamChatMessage } from "../api/client";
import type { ChatTurnMessage, KnowledgePassage, SseEvent, TimelineItem } from "../types/api";

export function useChatStream() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatTurnMessage[]>([]);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [passages, setPassages] = useState<KnowledgePassage[]>([]);
  const [activeStage, setActiveStage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const resetChat = useCallback(async (email: string) => {
    abortRef.current?.abort();
    const { session_id } = await api.startChat(email);
    setSessionId(session_id);
    setMessages([]);
    setTimeline([]);
    setPassages([]);
    setActiveStage(null);
    return session_id;
  }, []);

  const sendMessage = useCallback(
    async (email: string, text: string) => {
      const trimmed = text.trim();
      if (!trimmed || busy) return;

      setBusy(true);
      setActiveStage("triage");
      setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", text: trimmed }]);

      try {
        const sid = sessionId || (await resetChat(email));
        const controller = new AbortController();
        abortRef.current = controller;

        const handleEvent = (ev: SseEvent) => {
          if (ev.type === "stage") setActiveStage(ev.agent);
          else if (ev.type === "triage") {
            setTimeline((prev) => [
              ...prev,
              { id: crypto.randomUUID(), type: "triage", label: `Triage: ${ev.intent}`, detail: ev.order_id || undefined },
            ]);
          } else if (ev.type === "tool_start") {
            setTimeline((prev) => [
              ...prev,
              { id: ev.id || crypto.randomUUID(), type: "tool", label: ev.tool, server: ev.server, status: "running" },
            ]);
          } else if (ev.type === "tool_end") {
            setTimeline((prev) =>
              prev.map((item) =>
                item.id === ev.id ? { ...item, status: "done", elapsedMs: ev.elapsed_ms } : item,
              ),
            );
            if (ev.tool === "search_policy" && Array.isArray(ev.result?.results)) {
              setPassages(ev.result.results as KnowledgePassage[]);
            }
          } else if (ev.type === "check") {
            setTimeline((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                type: "check",
                label: ev.approved ? `Checker approved (${ev.stage})` : `Checker flagged (${ev.stage})`,
                status: ev.approved ? "done" : "warn",
              },
            ]);
          } else if (ev.type === "reply") {
            setMessages((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                text: ev.text,
                meta: `${ev.model || "model"} · ${ev.steps} calls · ${ev.elapsed_ms ?? 0}ms`,
              },
            ]);
            setActiveStage(null);
          } else if (ev.type === "error" || ev.type === "llm_error") {
            setMessages((prev) => [
              ...prev,
              { id: crypto.randomUUID(), role: "system", text: ev.message, error: true },
            ]);
            setActiveStage(null);
          }
        };

        await streamChatMessage(sid, trimmed, handleEvent, controller.signal);
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          setMessages((prev) => [
            ...prev,
            {
              id: crypto.randomUUID(),
              role: "system",
              text: err instanceof Error ? err.message : "Failed to send message",
              error: true,
            },
          ]);
        }
      } finally {
        setBusy(false);
        setActiveStage(null);
      }
    },
    [busy, resetChat, sessionId],
  );

  return { messages, timeline, passages, activeStage, busy, resetChat, sendMessage };
}
