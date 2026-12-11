import { X } from "lucide-react";
import { useState } from "react";
import { focusRing } from "../../theme/colors";
import type { Customer, KnowledgePassage, TimelineItem } from "../../types/api";
import { AccountTab } from "../inspector/AccountTab";
import { FlowDiagram } from "../inspector/FlowDiagram";
import { KnowledgeTab } from "../inspector/KnowledgeTab";
import { TimelineTab } from "../inspector/TimelineTab";

interface InspectorDrawerProps {
  open: boolean;
  onClose: () => void;
  activeStage: string | null;
  timeline: TimelineItem[];
  passages: KnowledgePassage[];
  customer: Customer | null;
}

type TabKey = "timeline" | "knowledge" | "account";

export function InspectorDrawer({
  open,
  onClose,
  activeStage,
  timeline,
  passages,
  customer,
}: InspectorDrawerProps) {
  const [tab, setTab] = useState<TabKey>("timeline");
  if (!open) return null;

  return (
    <aside
      aria-label="Behind the scenes"
      className="flex w-full flex-col border-l border-stone-200 bg-white lg:w-[400px] lg:shrink-0"
    >
      <div className="flex items-start justify-between border-b border-stone-200 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-stone-900">Behind the scenes</h2>
          <p className="text-xs text-stone-500">Triage → Policy agent (MCP) → Checker</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close inspector"
          className={`rounded-md p-1 text-ink-subtle hover:bg-stone-100 ${focusRing}`}
        >
          <X aria-hidden="true" className="h-4 w-4" />
        </button>
      </div>

      <FlowDiagram activeStage={activeStage} />

      <div className="flex border-b border-stone-200 px-4 text-xs font-medium">
        {(
          [
            ["timeline", `Timeline (${timeline.length})`],
            ["knowledge", `Knowledge (${passages.length})`],
            ["account", "Account"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            aria-pressed={tab === key}
            className={`border-b-2 px-3 py-2.5 transition ${focusRing} ${
              tab === key
                ? "border-brand text-brand"
                : "border-transparent text-ink-subtle hover:text-ink"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {tab === "timeline" && <TimelineTab items={timeline} />}
        {tab === "knowledge" && <KnowledgeTab passages={passages} />}
        {tab === "account" && <AccountTab customer={customer} />}
      </div>
    </aside>
  );
}
