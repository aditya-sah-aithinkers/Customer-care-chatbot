import { Database, PanelRight, RotateCcw } from "lucide-react";
import type { LlmStatus } from "../../types/api";

interface TopBarProps {
  status: LlmStatus | null;
  inspectorOpen: boolean;
  onToggleInspector: () => void;
  onOpenDb: () => void;
  onOpenReset: () => void;
}

export function TopBar({
  status,
  inspectorOpen,
  onToggleInspector,
  onOpenDb,
  onOpenReset,
}: TopBarProps) {
  const upServers = status ? Object.values(status.servers).filter((s) => s === "up").length : 0;
  const totalServers = status ? Object.keys(status.servers).length : 0;
  const healthy = Boolean(status?.ok);

  return (
    <header className="flex h-14 items-center justify-between border-b border-stone-200 bg-white px-4 sm:px-6">
      <div className="flex items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand font-serif text-lg font-bold italic text-white">
          m
        </span>
        <span className="text-base font-semibold tracking-tight text-stone-900">morrow</span>
        <span className="hidden text-xs text-stone-500 sm:inline">Customer care</span>
      </div>

      <div className="flex items-center gap-2">
        <div
          className="hidden items-center gap-2 rounded-full border border-stone-200 bg-stone-50 px-3 py-1 text-xs text-stone-600 md:flex"
          title={status?.error || "Model and MCP tool servers"}
        >
          <span
            className={`h-2 w-2 rounded-full ${healthy ? "bg-emerald-500" : "bg-amber-500"}`}
          />
          <span>
            {healthy
              ? `${status?.model ?? "Model"} · ${upServers}/${totalServers} MCP`
              : status?.error || "Connecting…"}
          </span>
        </div>

        <button
          type="button"
          onClick={onOpenDb}
          className="inline-flex items-center gap-1.5 rounded-lg border border-stone-200 px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100"
        >
          <Database className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Database</span>
        </button>

        <button
          type="button"
          onClick={onOpenReset}
          className="inline-flex items-center gap-1.5 rounded-lg border border-stone-200 px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Reset</span>
        </button>

        <button
          type="button"
          onClick={onToggleInspector}
          aria-expanded={inspectorOpen}
          className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
            inspectorOpen
              ? "border-brand bg-brand-soft text-brand"
              : "border-stone-200 text-stone-700 hover:bg-stone-100"
          }`}
        >
          <PanelRight className="h-3.5 w-3.5" />
          <span>Inspector</span>
        </button>
      </div>
    </header>
  );
}
