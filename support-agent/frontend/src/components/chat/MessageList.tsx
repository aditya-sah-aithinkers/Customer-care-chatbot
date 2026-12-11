import type { ChatTurnMessage } from "../../types/api";

interface MessageListProps {
  messages: ChatTurnMessage[];
  activeStage: string | null;
}

function bubbleClass(msg: ChatTurnMessage): string {
  if (msg.role === "user") return "bg-brand text-white";
  if (msg.error) return "border border-red-200 bg-danger-soft text-danger";
  if (msg.notice) return "border border-brand-soft bg-brand-soft text-brand";
  return "border border-stone-200 bg-white text-ink shadow-sm";
}

/** The conversation, announced politely to screen readers as a log (BR5.1). */
export function MessageList({ messages, activeStage }: MessageListProps) {
  return (
    <div
      role="log"
      aria-label="Conversation"
      aria-live="polite"
      className="flex flex-1 flex-col overflow-y-auto"
    >
      {messages.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center px-4 text-center">
          <div
            aria-hidden="true"
            className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-soft font-serif text-xl font-bold italic text-brand"
          >
            m
          </div>
          <h2 className="text-lg font-semibold text-ink">How can we help today?</h2>
          <p className="mt-1 max-w-md text-sm text-ink-muted">
            Ask about order status, delivery tracking, cancellations, refunds, or shop policies.
          </p>
        </div>
      ) : (
        <div className="flex-1 space-y-4 px-4 py-6 sm:px-8">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[82%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${bubbleClass(msg)}`}
              >
                {msg.text}
              </div>
              {msg.meta && <span className="mt-1 px-1 text-xs text-ink-subtle">{msg.meta}</span>}
            </div>
          ))}
          {activeStage && (
            <div className="flex items-center gap-2 text-xs text-ink-muted">
              <span aria-hidden="true" className="h-2 w-2 animate-pulse rounded-full bg-brand" />
              <span>Working ({activeStage})…</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
