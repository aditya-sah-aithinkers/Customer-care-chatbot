import { useState } from "react";
import { api } from "../../api/client";

interface ResetModalProps {
  open: boolean;
  onClose: () => void;
  onResetDone: () => void;
}

export function ResetModal({ open, onClose, onResetDone }: ResetModalProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const confirm = async () => {
    setLoading(true);
    setError(null);
    try {
      await api.resetDemoData();
      onResetDone();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <h2 className="text-base font-semibold text-stone-900">Reset demo data?</h2>
        <p className="mt-2 text-xs leading-relaxed text-stone-600">
          Restores seeded orders, refunds, tickets, and emails, refreshes pgvector embeddings, and
          restarts the MCP servers.
        </p>
        {error && <p className="mt-3 rounded-lg bg-red-50 p-2.5 text-xs text-red-700">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            className="rounded-lg border border-stone-200 px-3 py-1.5 text-xs font-medium text-stone-700"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={() => void confirm()}
            className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
          >
            {loading ? "Resetting…" : "Reset data"}
          </button>
        </div>
      </div>
    </div>
  );
}
