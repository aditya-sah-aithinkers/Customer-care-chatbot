import type { ChatTurnMessage } from "../../types/api";

interface MessageListProps {
  messages: ChatTurnMessage[];
  activeStage: string | null;
}

export function MessageList({ messages, activeStage }: MessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center px-4 text-center">
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-soft font-serif text-xl font-bold italic text-brand">
          m
        </div>
        <h2 className="text-lg font-semibold text-stone-900">How can we help today?</h2>
        <p className="mt-1 max-w-md text-sm text-stone-500">
          Ask about order status, delivery tracking, cancellations, refunds, or shop policies.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto px-4 py-6 sm:px-8">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
        >
          <div
            className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
              msg.role === "user"
                ? "bg-brand text-white"
                : msg.error
                  ? "border border-red-200 bg-red-50 text-red-800"
                  : "border border-stone-200 bg-white text-stone-800 shadow-sm"
            }`}
          >
            {msg.text}
          </div>
          {msg.meta && <span className="mt-1 px-1 text-[11px] text-stone-400">{msg.meta}</span>}
        </div>
      ))}
      {activeStage && (
        <div className="flex items-center gap-2 text-xs text-stone-500">
          <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
          <span>Working ({activeStage})…</span>
        </div>
      )}
    </div>
  );
}
