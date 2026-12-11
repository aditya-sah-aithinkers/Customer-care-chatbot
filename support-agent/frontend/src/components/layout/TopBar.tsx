import { Database, LogOut, PanelRight, RotateCcw } from "lucide-react";
import type { LlmStatus } from "../../types/api";
import { focusRing } from "../../theme/colors";
import { OperatorSignIn } from "./OperatorSignIn";

export interface OperatorAccessView {
  enabled: boolean;
  authorized: boolean;
  error: string | null;
  notice: string | null;
  signIn: (token: string) => Promise<boolean>;
  signOut: () => void;
}

interface TopBarProps {
  access: OperatorAccessView;
  status: LlmStatus | null;
  inspectorOpen: boolean;
  onToggleInspector: () => void;
  onOpenDb: () => void;
  onOpenReset: () => void;
}

const toolButton = `inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${focusRing}`;
const quietButton = `${toolButton} border-field text-ink-muted hover:bg-stone-100`;

/**
 * Brand strip. Operator tools (MCP status, Database, Reset, Inspector, Sign out) are only
 * rendered when operator mode is enabled and the token is authorized (BR2.1); otherwise at
 * most an "Operator sign-in" control is shown, and nothing when operator mode is off.
 */
export function TopBar({
  access,
  status,
  inspectorOpen,
  onToggleInspector,
  onOpenDb,
  onOpenReset,
}: TopBarProps) {
  const operator = access.enabled && access.authorized;
  const upServers = status ? Object.values(status.servers).filter((s) => s === "up").length : 0;
  const totalServers = status ? Object.keys(status.servers).length : 0;
  const healthy = Boolean(status?.ok);

  return (
    <header className="flex h-14 items-center justify-between border-b border-stone-200 bg-white px-4 sm:px-6">
      <div className="flex items-center gap-2.5">
        <span
          aria-hidden="true"
          className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand font-serif text-lg font-bold italic text-white"
        >
          m
        </span>
        <span className="text-base font-semibold tracking-tight text-ink">morrow</span>
        <span className="hidden text-xs text-ink-subtle sm:inline">Customer care</span>
      </div>

      <div className="flex items-center gap-2">
        {access.notice && (
          <p role="status" className="text-xs text-ink-muted">
            {access.notice}
          </p>
        )}

        {access.enabled && !operator && (
          <OperatorSignIn error={access.error} onSignIn={access.signIn} />
        )}

        {operator && (
          <>
            <div
              className="hidden items-center gap-2 rounded-full border border-stone-200 bg-surface-page px-3 py-1 text-xs text-ink-muted md:flex"
              title={status?.error || "Model and MCP tool servers"}
            >
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${healthy ? "bg-emerald-500" : "bg-amber-500"}`}
              />
              <span>
                {healthy
                  ? `${status?.model ?? "Model"} · ${upServers}/${totalServers} MCP`
                  : status?.error || "Connecting…"}
              </span>
            </div>

            <button type="button" onClick={onOpenDb} aria-label="Database" className={quietButton}>
              <Database aria-hidden="true" className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Database</span>
            </button>

            <button type="button" onClick={onOpenReset} aria-label="Reset" className={quietButton}>
              <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Reset</span>
            </button>

            <button
              type="button"
              onClick={onToggleInspector}
              aria-expanded={inspectorOpen}
              className={
                inspectorOpen ? `${toolButton} border-brand bg-brand-soft text-brand` : quietButton
              }
            >
              <PanelRight aria-hidden="true" className="h-3.5 w-3.5" />
              <span>Inspector</span>
            </button>

            <button type="button" onClick={access.signOut} className={quietButton}>
              <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
              <span>Sign out</span>
            </button>
          </>
        )}
      </div>
    </header>
  );
}
