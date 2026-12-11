# Requirements Analysis Questions

Every mentor issue (numbered 1-26 as in your request) becomes a requirement, whatever you answer here. These questions settle *what "fixed" means* for the issues where the code scan could not decide that for you. The scan (`aidlc/spaces/default/codekb/FDE_new/code-quality-assessment.md`) found that several structure issues already look resolved in this version of the code, and that some others are partly done.

## Q1. [Product owner] Issues 1-5 (frontend/backend not separated, one large file, all-Python UI, no component hierarchy, oversized pages) already look resolved in the current code. How should they be closed?
The scan found separate `support-agent/backend/` (Python) and `support-agent/frontend/` (React + TypeScript), a page/component/hook hierarchy, and no file over 350 lines. None of that has been proven by a running build or an automated check yet.

A. Close each with an automated guard that keeps it fixed: an architecture test (the frontend never imports backend code, the backend serves no UI), a file-size check in the local check script (fails over a set line limit), and a working frontend build (Recommended)
B. Close each with a written verification note only (a reviewer confirms the layout by reading the code)
C. Restructure further anyway (for example split the backend into separate deployable services)
X. Other (please specify)

[Answer]: A. Automated guards: architecture test, file-size check in the local check script, working frontend build

## Q2. [Developer] Issue 6 says the app launches from one root script, which isn't enterprise-grade. Today there's no launcher at all, and starting the app takes 6+ manual steps. What should starting the app look like?

A. One documented entry point per environment: `docker compose up` brings up the database, runs migrations, seeds and ingests the policy documents automatically (as one-shot init services), then starts backend and frontend; plus a task runner (`make`/`just` targets such as `dev`, `test`, `check`, `reset`) for local development (Recommended)
B. Only fix Docker Compose so `docker compose up` initialises everything; no task runner
C. A single root launcher script (`start.sh`/`start.ps1`) that runs the steps in order
X. Other (please specify)

[Answer]: A. docker compose up with one-shot init services (migrate, seed, ingest) plus a task runner (dev, test, check, reset)

## Q3. [Product owner] Issue 23: should the chatbot keep answering policy questions after the source policy files are removed? Today, searches read only the vector database, so answers survive the removal. But pressing Reset re-runs ingest, which deletes the stored chunks of any file that's gone, so the knowledge base empties.

A. Yes, always: the stored knowledge base is the source of truth once ingested. Ingest never deletes chunks unless run with an explicit prune option, and Reset never prunes. An end-to-end test removes the real files, runs Reset, asks a policy question and checks for a grounded answer (Recommended)
B. Answers survive file removal until the next Reset; Reset mirrors the folder (removed files are removed from the knowledge base). Document this and test both halves
C. Store the source documents themselves in the database, so the files on disk are no longer needed after the first ingest
X. Other (please specify)

[Answer]: X. Other: "See Db is the sorce of truth okay if we delete the files ik that policy will look inthe db and not in the files but if new files get added or deleted then db should be updated too " (follow-up: Q9)

## Q4. [Product owner] Issues 9-13 (no brainstorming or planning, vision not settled, AI code not corrected, unclear where code ends up, no research into project structure or competitors) are about process, not code. What closes them?

A. Written, reviewable evidence in the repo: a vision and problem statement, a short research note (how comparable open-source support bots and agent projects are structured, plus 3-5 competing support-chatbot products compared), and this AI-DLC record (plans, approvals, reviews) as proof of how and where code is generated. Each is linked from the checklist (Recommended)
B. The AI-DLC record alone; no separate vision or research documents
C. Option A, plus a full market-research study (positioning, pricing, market size)
X. Other (please specify)

[Answer]: A. Vision and problem statement, research note (project structure + 3-5 competitors), and the AI-DLC record, linked from the checklist

## Q5. [Designer] Issues 16-18: the first screen gives a bad impression (the sidebar), the design was AI-generated with no research, and the visible layer was neglected. How far should the UI work go?
Today the side panel starts closed, but the top bar still shows operator tools (Database, Reset, MCP status) to customers, the "DM Sans" font is named but never loaded, and there are no accessibility or visual tests. You asked for an /impeccable critique before any UI change.

A. Run the /impeccable critique, write a short design research note (3-5 reference support-chat UIs), then redesign the first screen from both: customer view by default, operator tools moved behind an explicit operator mode, fixed typography, and accessibility checks (keyboard use, contrast at WCAG 2.1 AA) in tests (Recommended)
B. Critique + fix only what the critique flags as high severity
C. A full visual redesign of every screen and component
X. Other (please specify)

[Answer]: A. /impeccable critique, design research note, first-screen redesign (customer view default, operator mode, typography), keyboard and WCAG 2.1 AA contrast tests

## Q6. [Security engineer] Issue 21 (proof-of-concept level): the admin and console endpoints (Reset, tool console, scenario runner, table dumps) have no authentication, and `/api/call` lets a caller act as any customer. What should production-level mean for them?

A. Operator endpoints need an operator token (from an environment variable), are off by default unless an operator mode is enabled, and are not exposed through the public proxy; customer sign-in stays the demo picker, documented as a known limit (Recommended)
B. Keep them open but disabled entirely in a "production" configuration
C. Add real user accounts and sign-in for both customers and operators
X. Other (please specify)

[Answer]: A. Operator token from env var, off unless operator mode enabled, not exposed via public proxy; demo customer picker documented as known limit

## Q7. [Architect] Issues 14-15 (context management): context trimming exists but has gaps. The Policy agent's message history grows without limit in memory, the rolling summary keeps only order IDs and tool names (no amounts, refund results or ticket numbers), and sessions are lost on restart. How far should this go?

A. Bound the in-memory history, make the summary keep the facts the checker relies on (order IDs, amounts, refund and ticket outcomes), and rebuild a session from the stored `chat_turns` after a restart. Each has a test, and it doesn't change the Triage → Policy → Checker flow (Recommended)
B. Bound the history and improve the summary only; sessions stay in memory
C. Move sessions to an external store (for example Redis) as well, ready for several backend replicas
X. Other (please specify)

[Answer]: A. Bounded history, summary keeps checker-relied facts, sessions rebuilt from chat_turns after restart; each tested; flow unchanged

## Q8. [Product owner] Issues 24-26 (free AI tools limit the work, work stalled when credits ran out, the coding tool didn't fit AI-DLC) are about your tooling, not the product. What closes them?

A. A short tooling note in `docs/`: the AI tools and model providers chosen (with paid or fallback options), how the app keeps working when one LLM provider is unavailable (the existing provider switch, tested), and how work continues through AI-DLC in Claude Code. The provider fallback gets an automated test (Recommended)
B. The tooling note only, with no code change
C. Record them as out of scope for this work (personal tooling decisions)
X. Other (please specify)

[Answer]: X. Other: "leave this as i am on paid version of claude nowso we can skip this but we can add something or download a skill that can help save our token ?" (issues 24-26 closed by the move to a paid Claude plan; token-saving follow-up: Q10)

## Q9. [Product owner] Follow-up to Q3: the knowledge base is the source of truth, and it should follow files being added or deleted. When should a change to the policy folder reach the database?
Your two statements pull in opposite directions unless the timing is fixed. "Delete the files and the bot still answers from the DB" only holds until the database is synced with the folder; once a deleted file is synced, its policy is gone from the bot too.

A. Only on an explicit sync step (`make kb-sync`, or an operator action): new files are added, changed files re-indexed, deleted files removed. Nothing else touches the knowledge base: Reset restores shop data but leaves it alone, and so does start-up. Tests prove both halves: deleting files without a sync still gives grounded answers; after a sync, the deleted policy is no longer used (Recommended)
B. Automatically whenever Reset runs or the app starts (as today): between those moments the bot answers from the database
C. Immediately: a file watcher syncs the database as soon as a file is added or deleted
X. Other (please specify)

[Answer]: A. Explicit sync only; Reset and start-up leave the knowledge base alone; tests prove answers survive deletion before sync and stop after it

## Q10. [Developer] Follow-up to Q8: you asked whether we can add something to save tokens while working on this repo. Which should become a requirement?
Most token cost in Claude Code comes from what gets read into context: big folders, long instruction files, and repeated exploration. AI-DLC already helps by keeping decisions in files instead of the chat. Downloading third-party skills carries risk: a vendored skill in this repo already has a critical security-scan finding.

A. Context hygiene in the repo, no new downloads: `.claudeignore` covering `.venv/`, `node_modules/`, `dist/`, databases, caches and the vendored skills; `CLAUDE.md` kept short and pointing to `docs/` instead of repeating them; a short "working with Claude Code" note (use `/compact` and `/context`, keep one AI-DLC stage per session). A check keeps `CLAUDE.md` under a line limit (Recommended)
B. Option A, plus remove the unused vendored skills (`.agents/`, the Vercel skills in `skills-lock.json`) so they aren't loaded or scanned
C. Nothing: leave tooling out of this work
X. Other (please specify)

[Answer]: A. Context hygiene: .claudeignore, short CLAUDE.md with a line-limit check, working-with-Claude-Code note; no downloads
