import type { RestoredDraft } from "../../hooks/useChatStream";
import type { ChatTurnMessage, Customer } from "../../types/api";
import { Composer } from "./Composer";
import { CustomerSwitcher } from "./CustomerSwitcher";
import { MessageList } from "./MessageList";
import { SuggestionChips } from "./SuggestionChips";

interface ChatPaneProps {
  customers: Customer[];
  selectedCustomer: Customer | null;
  onSelectCustomer: (customer: Customer) => void;
  messages: ChatTurnMessage[];
  activeStage: string | null;
  busy: boolean;
  restoredDraft?: RestoredDraft | null;
  onSend: (text: string) => void;
  onNewChat: () => void;
}

export function ChatPane({
  customers,
  selectedCustomer,
  onSelectCustomer,
  messages,
  activeStage,
  busy,
  restoredDraft = null,
  onSend,
  onNewChat,
}: ChatPaneProps) {
  return (
    <section aria-label="Support chat" className="flex min-w-0 flex-1 flex-col bg-stone-50">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-200 bg-white px-4 py-3 sm:px-8">
        <div>
          <h1 className="text-sm font-semibold text-stone-900">Morrow Assistant</h1>
          <p className="text-xs text-stone-500">
            Answers from shop policies and real order records
          </p>
        </div>
        <CustomerSwitcher
          customers={customers}
          selected={selectedCustomer}
          onSelect={onSelectCustomer}
        />
      </div>

      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col overflow-hidden">
        <MessageList messages={messages} activeStage={activeStage} />
        <SuggestionChips visible={messages.length === 0 && !busy} onPick={onSend} />
      </div>

      <Composer
        disabled={busy || !selectedCustomer}
        onSend={onSend}
        onNewChat={onNewChat}
        restoredDraft={restoredDraft}
      />
    </section>
  );
}
