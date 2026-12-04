import { useEffect, useState } from "react";
import { ChatPane } from "../components/chat/ChatPane";
import { InspectorDrawer } from "../components/layout/InspectorDrawer";
import { TopBar } from "../components/layout/TopBar";
import { DatabaseModal } from "../components/modals/DatabaseModal";
import { ResetModal } from "../components/modals/ResetModal";
import { useChatStream } from "../hooks/useChatStream";
import { useCustomers } from "../hooks/useCustomers";
import { useSystemStatus } from "../hooks/useSystemStatus";

export function SupportChatPage() {
  const { customers, selected, setSelected, load: loadCustomers } = useCustomers();
  const { status, refresh: refreshStatus } = useSystemStatus();
  const { messages, timeline, passages, activeStage, busy, resetChat, sendMessage } = useChatStream();

  // Keep first screen clean and chat-focused; presenter opens Inspector when needed.
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [dbOpen, setDbOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);

  useEffect(() => {
    void loadCustomers();
    void refreshStatus();
  }, [loadCustomers, refreshStatus]);

  const handleSelectCustomer = (customer: typeof selected) => {
    if (!customer) return;
    setSelected(customer);
    void resetChat(customer.email);
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-stone-50">
      <TopBar
        status={status}
        inspectorOpen={inspectorOpen}
        onToggleInspector={() => setInspectorOpen((v) => !v)}
        onOpenDb={() => setDbOpen(true)}
        onOpenReset={() => setResetOpen(true)}
      />

      <main className="flex min-h-0 flex-1 overflow-hidden">
        <ChatPane
          customers={customers}
          selectedCustomer={selected}
          onSelectCustomer={handleSelectCustomer}
          messages={messages}
          activeStage={activeStage}
          busy={busy}
          onSend={(text) => selected && void sendMessage(selected.email, text)}
          onNewChat={() => selected && void resetChat(selected.email)}
        />
        <InspectorDrawer
          open={inspectorOpen}
          onClose={() => setInspectorOpen(false)}
          activeStage={activeStage}
          timeline={timeline}
          passages={passages}
          customer={selected}
        />
      </main>

      <DatabaseModal open={dbOpen} onClose={() => setDbOpen(false)} />
      <ResetModal
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        onResetDone={() => {
          void refreshStatus();
          if (selected) void resetChat(selected.email);
        }}
      />
    </div>
  );
}
