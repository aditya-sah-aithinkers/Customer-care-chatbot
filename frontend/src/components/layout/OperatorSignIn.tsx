import { KeyRound } from "lucide-react";
import { FormEvent, useId, useState } from "react";
import { focusRing } from "../../theme/colors";

interface OperatorSignInProps {
  error: string | null;
  onSignIn: (token: string) => Promise<boolean>;
}

const buttonBase = `inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${focusRing}`;

/**
 * The operator token entry (BR2.2). Rendered only when operator mode is enabled.
 * The field is uncontrolled so the token never becomes a DOM attribute (NFR3.1).
 */
export function OperatorSignIn({ error, onSignIn }: OperatorSignInProps) {
  const [open, setOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const titleId = useId();
  const fieldId = useId();
  const errorId = useId();

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const token = String(new FormData(form).get("token") ?? "");
    setSubmitting(true);
    const accepted = await onSignIn(token);
    setSubmitting(false);
    if (accepted) setOpen(false);
    else form.reset();
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={`${buttonBase} border-field text-ink-muted hover:bg-stone-100`}
      >
        <KeyRound aria-hidden="true" className="h-3.5 w-3.5" />
        <span>Operator sign-in</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
            className="w-full max-w-sm rounded-xl bg-white p-5 shadow-xl"
          >
            <h2 id={titleId} className="text-base font-semibold text-ink">
              Operator sign-in
            </h2>
            <p className="mt-1 text-sm text-ink-muted">
              Enter the operator token to see the database, reset and inspector tools.
            </p>
            <form onSubmit={handleSubmit} className="mt-4 space-y-3">
              <label htmlFor={fieldId} className="block text-sm font-medium text-ink">
                Operator token
              </label>
              <input
                id={fieldId}
                name="token"
                type="password"
                autoComplete="off"
                autoFocus
                required
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? errorId : undefined}
                className={`w-full rounded-lg border border-field px-3 py-2 text-sm text-ink ${focusRing}`}
              />
              {error && (
                <p id={errorId} role="alert" className="text-sm text-danger">
                  {error}
                </p>
              )}
              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className={`${buttonBase} border-field text-ink-muted hover:bg-stone-100`}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className={`${buttonBase} border-brand bg-brand text-white hover:bg-brand-hover disabled:opacity-60`}
                >
                  Sign in
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
