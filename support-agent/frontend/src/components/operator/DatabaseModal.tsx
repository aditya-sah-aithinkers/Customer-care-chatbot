import { RefreshCw, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import type { DbSummaryResponse, DbTableRowsResponse } from "../../types/api";

interface DatabaseModalProps {
  open: boolean;
  onClose: () => void;
}

export function DatabaseModal({ open, onClose }: DatabaseModalProps) {
  const [summary, setSummary] = useState<DbSummaryResponse | null>(null);
  const [table, setTable] = useState("orders");
  const [data, setData] = useState<DbTableRowsResponse | null>(null);
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<"demo" | "all">("demo");
  const [changedOnly, setChangedOnly] = useState(false);

  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [sum, rows] = await Promise.all([
        api.getDbSummary(),
        api.getDbTable(table, { q: query, scope, changed: changedOnly }),
      ]);
      setSummary(sum);
      setData(rows);
      setError(null);
    } catch (err) {
      // A 401/404 also ends operator mode (handled in api/client.ts); show the reason here.
      setError(err instanceof Error ? err.message : "Could not load the database.");
    }
  }, [changedOnly, query, scope, table]);

  useEffect(() => {
    // Fetch on open: refresh() sets state only after its requests resolve, never synchronously
    // in this effect body; the rule cannot see past the await.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (open) void refresh();
  }, [open, refresh]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="flex max-h-[85vh] w-full max-w-5xl flex-col rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-stone-200 px-5 py-3.5">
          <div>
            <h2 className="text-sm font-semibold text-stone-900">Database viewer</h2>
            <p className="text-xs text-stone-500">
              {summary?.reset_at
                ? `Last reset: ${summary.reset_at}`
                : "Read-only whitelisted views"}
            </p>
            {error && (
              <p role="alert" className="text-xs text-danger">
                {error}
              </p>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void refresh()}
              className="inline-flex items-center gap-1 rounded-lg border border-stone-200 px-2.5 py-1.5 text-xs hover:bg-stone-100"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close"
              className="p-1 text-stone-500"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex gap-1.5 overflow-x-auto border-b border-stone-200 px-5 py-2">
          {summary?.tables.map((t) => (
            <button
              key={t.name}
              type="button"
              onClick={() => setTable(t.name)}
              className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-medium ${
                table === t.name
                  ? "bg-brand text-white"
                  : "bg-stone-100 text-stone-700 hover:bg-stone-200"
              }`}
            >
              {t.label} ({t.total})
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 border-b border-stone-200 px-5 py-2.5 text-xs">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter rows…"
            className="w-60 rounded-lg border border-stone-200 px-2.5 py-1.5"
          />
          <button
            type="button"
            onClick={() => setScope((s) => (s === "demo" ? "all" : "demo"))}
            className="rounded-lg border border-stone-200 px-2.5 py-1.5"
          >
            Scope: {scope}
          </button>
          <label className="flex items-center gap-1.5 text-stone-600">
            <input
              type="checkbox"
              checked={changedOnly}
              onChange={(e) => setChangedOnly(e.target.checked)}
            />
            Changed since reset
          </label>
        </div>

        <div className="flex-1 overflow-auto p-5">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-stone-200 text-stone-500">
                {data?.columns.map((col) => (
                  <th key={col} className="px-2 py-2 font-medium">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data?.rows.map((row, idx) => (
                <tr
                  key={idx}
                  className={`border-b border-stone-100 ${row._changed ? "bg-amber-50/70" : ""}`}
                >
                  {data.columns.map((col) => (
                    <td
                      key={col}
                      className="max-w-[220px] truncate px-2 py-2 font-mono text-[11px] text-stone-700"
                    >
                      {String(row[col] ?? "")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
