interface FlowDiagramProps {
  activeStage: string | null;
}

const STAGES = [
  { id: "triage", label: "Triage" },
  { id: "policy", label: "Policy agent" },
  { id: "checker", label: "Checker" },
];

export function FlowDiagram({ activeStage }: FlowDiagramProps) {
  return (
    <div className="flex items-center justify-between gap-2 border-b border-stone-200 bg-stone-50 px-4 py-2.5">
      {STAGES.map((stage, idx) => {
        const active = activeStage === stage.id;
        return (
          <div key={stage.id} className="flex flex-1 items-center gap-2">
            <div
              className={`flex-1 rounded-lg border px-2 py-1.5 text-center text-xs font-medium transition ${
                active
                  ? "border-brand bg-brand-soft text-brand"
                  : "border-stone-200 bg-white text-stone-600"
              }`}
            >
              {stage.label}
            </div>
            {idx < STAGES.length - 1 && <span className="text-xs text-stone-300">→</span>}
          </div>
        );
      })}
    </div>
  );
}
