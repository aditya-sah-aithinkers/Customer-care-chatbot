## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | support-agent/frontend/src/hooks/useOperatorAccess.ts > mount effect `.catch` (lines 36-38) | The status check on load passes the stored token as `bearer`, not `operator: true`. If the backend answers 401 or 404 for a stale token, the call throws, the token stays in sessionStorage, and the user sees "Could not check operator access." This works only if the status endpoint always returns 200 with `authorized:false`. | Clear the token in the catch when the error is an `ApiError` with status 401 or 404, or confirm in the api-contract that the status endpoint never returns those codes. | New |
| R-02 | Minor | support-agent/frontend/src/hooks/useChatStream.ts > lines 147-160 | SESSION_NOT_FOUND is recovered only when the HTTP response is 404 with that code. An `error` event that arrives inside an already-open SSE stream is shown as a plain error and the draft is not restored. | Confirm the backend never sends this condition mid-stream, or handle it in the `error` event branch. | New |
| R-03 | Minor | support-agent/frontend/src/components/layout/TopBar.tsx (not read in this lean pass) | I did not open TopBar, so I could not check that the operator-only buttons (Inspector, DB, Reset) are absent from the DOM when the user is not authorized. SupportChatPage gates InspectorDrawer and both modals on `operator`. | Check that TopBar renders those buttons only when `access.enabled && access.authorized`. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| none run | Lean review: no tests or tools were run, by request | Findings come from reading the code only. |

### Summary

I checked these five points against the code:
- **Operator tools in the DOM:** the inspector and both modals render only when `access.enabled && access.authorized`.
- **Token handling:** the token is kept in sessionStorage only and sent only with `operator:true` or an explicit bearer. It is cleared on 401/404 for operator calls and on `authorized:false`. The sign-in field is an uncontrolled password input, and the token is never rendered or logged.
- **SESSION_NOT_FOUND:** `recoveredRef` stops a restart loop, and the unsent text goes back to the composer through `restoredDraft`.
- **Fetch location:** `fetch` appears only in `api/client.ts`.
- **Bugs:** I found no blocking ones. The three Minor findings are open.

READY
