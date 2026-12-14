import { useEffect, useState } from "react";
import { ChatPane } from "../components/chat/ChatPane";
import { InspectorDrawer } from "../components/layout/InspectorDrawer";
import { TopBar } from "../components/layout/TopBar";
import { DatabaseModal } from "../components/operator/DatabaseModal";
import { ResetModal } from "../components/operator/ResetModal";
import { useChatStream } from "../hooks/useChatStream";
import { useCustomers } from "../hooks/useCustomers";
import { useOperatorAccess } from "../hooks/useOperatorAccess";
import { useSystemStatus } from "../hooks/useSystemStatus";

export function SupportChatPage() {
  const { customers, selected, setSelected, load: loadCustomers } = useCustomers();
  const { status, refresh: refreshStatus } = useSystemStatus();
  const access = useOperatorAccess();
  const operator = access.enabled && access.authorized;
  const chat = useChatStream();

  // Keep first screen clean and chat-focused; the operator opens the Inspector when needed.
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [dbOpen, setDbOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);

  useEffect(() => {
    void loadCustomers();
  }, [loadCustomers]);

  // The model and MCP status is operator information: only fetched for the operator view.
  useEffect(() => {
    if (operator) void refreshStatus();
  }, [operator, refreshStatus]);

  const handleSelectCustomer = (customer: typeof selected) => {
    if (!customer) return;
    setSelected(customer);
    void chat.resetChat(customer.email);
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-surface-page">
      <TopBar
        access={access}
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
          messages={chat.messages}
          activeStage={chat.activeStage}
          busy={chat.busy}
          restoredDraft={chat.restoredDraft}
          onSend={(text) => selected && void chat.sendMessage(selected.email, text)}
          onNewChat={() => selected && void chat.resetChat(selected.email)}
        />
        {operator && (
          <InspectorDrawer
            open={inspectorOpen}
            onClose={() => setInspectorOpen(false)}
            activeStage={chat.activeStage}
            timeline={chat.timeline}
            passages={chat.passages}
            customer={selected}
          />
        )}
      </main>

      {operator && (
        <>
          <DatabaseModal open={dbOpen} onClose={() => setDbOpen(false)} />
          <ResetModal
            open={resetOpen}
            onClose={() => setResetOpen(false)}
            onResetDone={() => {
              void refreshStatus();
              if (selected) void chat.resetChat(selected.email);
            }}
          />
        </>
      )}
    </div>
  );
}
