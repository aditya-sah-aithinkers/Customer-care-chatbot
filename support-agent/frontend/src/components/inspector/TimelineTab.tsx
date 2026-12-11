import type { TimelineItem } from "../../types/api";

export function TimelineTab({ items }: { items: TimelineItem[] }) {
  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-stone-200 p-6 text-center text-xs text-stone-500">
        Send a message to watch triage, MCP tool calls, and checker verdicts live.
      </div>
    );
  }

  return (
    <ol className="space-y-2.5">
      {items.map((item) => (
        <li
          key={item.id}
          className="rounded-lg border border-stone-200 bg-stone-50 px-3 py-2 text-xs"
        >
          <div className="flex items-center justify-between gap-2 font-medium text-stone-800">
            <span>{item.label}</span>
            {item.elapsedMs !== undefined && (
              <span className="text-[11px] text-stone-400">{item.elapsedMs}ms</span>
            )}
          </div>
          {(item.server || item.detail) && (
            <p className="mt-0.5 text-[11px] text-stone-500">
              {[item.server, item.detail].filter(Boolean).join(" · ")}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}
