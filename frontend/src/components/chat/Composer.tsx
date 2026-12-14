import { ArrowRight } from "lucide-react";
import { FormEvent, useState } from "react";
import type { RestoredDraft } from "../../hooks/useChatStream";
import { focusRing } from "../../theme/colors";

interface ComposerProps {
  disabled: boolean;
  onSend: (text: string) => void;
  onNewChat: () => void;
  /** Unsent text handed back after a session ended (BR3.1). */
  restoredDraft?: RestoredDraft | null;
}

export function Composer({ disabled, onSend, onNewChat, restoredDraft = null }: ComposerProps) {
  const [draft, setDraft] = useState("");
  const [appliedRestoreId, setAppliedRestoreId] = useState<number | null>(null);

  // Apply each restore once, and only into an empty composer: never overwrite new typing.
  if (restoredDraft && restoredDraft.id !== appliedRestoreId) {
    setAppliedRestoreId(restoredDraft.id);
    if (!draft.trim()) setDraft(restoredDraft.text);
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || disabled) return;
    setDraft("");
    onSend(trimmed);
  };

  return (
    <div className="border-t border-stone-200 bg-white px-4 py-3 sm:px-8">
      <form
        aria-label="Send a message"
        onSubmit={handleSubmit}
        className="mx-auto flex max-w-3xl items-end gap-2"
      >
        <label htmlFor="composer-message" className="sr-only">
          Your message
        </label>
        <textarea
          id="composer-message"
          rows={1}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSubmit(e);
            }
          }}
          placeholder="Ask about an order, a return, delivery…"
          className={`flex-1 resize-none rounded-xl border border-field px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle ${focusRing}`}
        />
        <button
          type="submit"
          disabled={disabled || !draft.trim()}
          aria-label="Send"
          className={`flex h-10 w-10 items-center justify-center rounded-xl bg-brand text-white transition hover:bg-brand-hover disabled:opacity-40 ${focusRing}`}
        >
          <ArrowRight aria-hidden="true" className="h-4 w-4" />
        </button>
      </form>
      <p className="mx-auto mt-2 flex max-w-3xl items-center justify-between text-xs text-ink-subtle">
        <span>Refunds and cancellations are checked against shop rules by backend tools.</span>
        <button
          type="button"
          onClick={onNewChat}
          className={`rounded underline hover:text-ink ${focusRing}`}
        >
          New chat
        </button>
      </p>
    </div>
  );
}
