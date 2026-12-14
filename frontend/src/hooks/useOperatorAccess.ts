import { useCallback, useEffect, useState } from "react";
import { ApiError, api, onOperatorAuthLost, operatorToken } from "../api/client";

const NOT_ACCEPTED = "That token was not accepted.";
const SESSION_ENDED = "Operator session ended.";
const CHECK_FAILED = "Could not check operator access.";

/**
 * Operator mode (BR2.1-BR2.3): asks `/api/operator/status` on load, signs in with a token
 * kept in sessionStorage, and drops back to the customer view when the token is refused
 * or revoked. Only 401/404 or `authorized: false` remove a token; a 5xx or a network
 * error keeps it (NFR3.7). The token is never logged or rendered.
 */
export function useOperatorAccess() {
  const [ready, setReady] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [authorized, setAuthorized] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const stored = operatorToken.get();
    api
      .getOperatorStatus(stored ?? undefined)
      .then((status) => {
        if (!active) return;
        setEnabled(status.enabled);
        if (stored && status.authorized) {
          setAuthorized(true);
        } else if (stored) {
          operatorToken.clear();
          setNotice(SESSION_ENDED);
        }
      })
      .catch(() => {
        if (active) setError(CHECK_FAILED);
      })
      .finally(() => {
        if (active) setReady(true);
      });
    const unsubscribe = onOperatorAuthLost(() => {
      setAuthorized(false);
      setNotice(SESSION_ENDED);
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  const signIn = useCallback(async (token: string): Promise<boolean> => {
    const candidate = token.trim();
    setError(null);
    setNotice(null);
    if (!candidate) {
      setError(NOT_ACCEPTED);
      return false;
    }
    try {
      const status = await api.getOperatorStatus(candidate);
      if (!status.authorized) {
        setError(NOT_ACCEPTED);
        return false;
      }
      operatorToken.set(candidate);
      setEnabled(status.enabled);
      setAuthorized(true);
      return true;
    } catch (err) {
      setError(err instanceof ApiError ? NOT_ACCEPTED : CHECK_FAILED);
      return false;
    }
  }, []);

  const signOut = useCallback(() => {
    operatorToken.clear();
    setAuthorized(false);
  }, []);

  const dismissNotice = useCallback(() => setNotice(null), []);

  return { ready, enabled, authorized, error, notice, signIn, signOut, dismissNotice };
}
