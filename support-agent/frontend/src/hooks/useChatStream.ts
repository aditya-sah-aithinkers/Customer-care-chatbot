import { useCallback, useRef, useState } from "react";
import { ApiError, api, streamChatMessage } from "../api/client";
import type { ChatTurnMessage, KnowledgePassage, SseEvent, TimelineItem } from "../types/api";

export const SESSION_ENDED_NOTICE = "Your earlier conversation ended. We started a new one.";

/** Unsent text handed back to the composer; `id` changes on every restore. */
export interface RestoredDraft {
  id: number;
  text: string;
}

function isSessionNotFound(err: unknown): boolean {
  return err instanceof ApiError && err.status === 404 && err.code === "SESSION_NOT_FOUND";
}

function errorMessage(text: string): ChatTurnMessage {
  return { id: crypto.randomUUID(), role: "system", text, error: true };
}

export function useChatStream() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatTurnMessage[]>([]);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [passages, setPassages] = useState<KnowledgePassage[]>([]);
  const [activeStage, setActiveStage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [restoredDraft, setRestoredDraft] = useState<RestoredDraft | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  // True after an automatic new session, until a message gets through: stops a restart loop.
  const recoveredRef = useRef(false);
  const draftIdRef = useRef(0);

  const startSession = useCallback(async (email: string) => {
    abortRef.current?.abort();
    const { session_id } = await api.startChat(email);
    setSessionId(session_id);
    setMessages([]);
    setTimeline([]);
    setPassages([]);
    setActiveStage(null);
    return session_id;
  }, []);

  const resetChat = useCallback(
    async (email: string) => {
      recoveredRef.current = false;
      return startSession(email);
    },
    [startSession],
  );

  /** BR3.1: one new session, a notice, the text back in the composer; nothing is resent. */
  const recoverEndedSession = useCallback(
    async (email: string, unsent: string) => {
      recoveredRef.current = true;
      await startSession(email);
      setMessages([
        { id: crypto.randomUUID(), role: "system", text: SESSION_ENDED_NOTICE, notice: true },
      ]);
      draftIdRef.current += 1;
      setRestoredDraft({ id: draftIdRef.current, text: unsent });
    },
    [startSession],
  );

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
              {
                id: crypto.randomUUID(),
                type: "triage",
                label: `Triage: ${ev.intent}`,
                detail: ev.order_id || undefined,
              },
            ]);
          } else if (ev.type === "tool_start") {
            setTimeline((prev) => [
              ...prev,
              {
                id: ev.id || crypto.randomUUID(),
                type: "tool",
                label: ev.tool,
                server: ev.server,
                status: "running",
              },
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
                label: ev.approved
                  ? `Checker approved (${ev.stage})`
                  : `Checker flagged (${ev.stage})`,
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
        recoveredRef.current = false;
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (isSessionNotFound(err) && !recoveredRef.current) {
          try {
            await recoverEndedSession(email, trimmed);
          } catch (startErr) {
            const text =
              startErr instanceof Error ? startErr.message : "Could not start a new chat";
            setMessages((prev) => [...prev, errorMessage(text)]);
          }
          return;
        }
        const text = err instanceof Error ? err.message : "Failed to send message";
        setMessages((prev) => [...prev, errorMessage(text)]);
      } finally {
        setBusy(false);
        setActiveStage(null);
      }
    },
    [busy, recoverEndedSession, resetChat, sessionId],
  );

  return {
    messages,
    timeline,
    passages,
    activeStage,
    busy,
    restoredDraft,
    resetChat,
    sendMessage,
  };
}
