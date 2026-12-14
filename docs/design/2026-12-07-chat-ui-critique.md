# Chat UI critique (2026-12-07)

Scope: the support chat at `frontend/src/pages/SupportChatPage.tsx` as it stood before unit u6.
Mentor issues: #16 (operator tools shown to customers), #17 (redesign without evidence),
#18 (typography, contrast, accessibility).

Method: a hand review of the code and the rendered page. The project rule asks for an
`/impeccable` critique before the chat UI changes; `/impeccable` is **not installed** in this
environment (Q1), so this critique was written by hand against the same headings.

## 1. First screen

- The top bar shows **Database**, **Reset** and **Inspector** next to the brand on every load.
  These are operator tools; a customer has no use for them and Reset is destructive (#16).
- An MCP status pill ("model · 3/3 MCP") is shown to customers. It leaks internal topology and
  reads as an error when it says "Connecting…".
- The welcome ("How can we help today?") and the four suggestion chips are good and should stay
  the centre of the first screen.
- The "Demo account" picker is the only way to say who the customer is; it is fine for the demo
  but must stay keyboard-reachable and labelled.

## 2. Hierarchy

- Two headers stack: the top bar and the chat header ("Morrow Assistant"). The chat header carries
  the real task (who am I, what can I ask); the top bar mostly carries operator tools.
- Once operator tools leave the customer view, the top bar becomes a quiet brand strip and the
  chat header leads.

## 3. Typography

- `index.css` asks for "DM Sans", which is never loaded, so every user sees a different system
  fallback (#18). The intended face silently fails.
- Sizes are small: 11 px meta text and 10 px score badges. Meta text at 11 px is acceptable only
  with strong contrast.
- Decision: self-host Inter 400/500/600 (`@fontsource/inter`) with the stack
  `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`.

## 4. Colour and contrast

- `text-stone-400` (#a8a29e) on white is about 2.5:1. It is used for message meta, the composer
  footnote and Knowledge sources, all below the WCAG AA 4.5:1 text floor.
- The composer border `stone-300` on white is about 1.5:1, under the 3:1 floor for UI components.
- The brand green (#2f5a46) with white text is about 7.9:1 and stays.
- Colours are scattered as Tailwind literals; nothing tests them. Decision: one token file
  (`frontend/src/theme/colors.ts`) that Tailwind reads and a unit test checks.

## 5. Operator clutter

- Database, Reset, MCP status and the Inspector drawer are rendered for everyone (#16). Hiding them
  with CSS would still leave them in the DOM and the tab order.
- Decision: they are not rendered unless operator mode is on (`/api/operator/status` says
  `enabled`) and the operator's token is authorized. When mode is on but no token is held, one
  small "Operator sign-in" control is shown.

## 6. Accessibility

- Focus: the select and textarea use `focus:outline-none` with only a border colour change, which
  is hard to see; buttons have no focus style at all.
- Labels: the Send icon button has `aria-label`; the textarea has only a placeholder, which is not
  a label.
- The message list is not announced: new replies are not in a live region.
- Keyboard: the path pick account -> type -> Enter works, but the focus is invisible on the way.
- Decision: a visible `focus-visible` ring on every control, a real label for the message field,
  the message list as a polite `log` region, and automated axe tests in Vitest.

## 7. Other findings

- After a backend restart or Reset the stored session id is unknown; the stream answers 404
  `SESSION_NOT_FOUND` and the customer is stuck on an error. The screen should start a new
  session, say so, and give the unsent text back.
- The Knowledge tab reads `content` and `score`, but the backend sends `text` and `similarity`,
  so passages show no text and no score (#22).

## Summary of changes for u6

| Finding | Change |
|---|---|
| Operator tools on the first screen | Not rendered unless enabled and authorized |
| DM Sans never loaded | Inter self-hosted with fallback stack |
| Low-contrast grey text and borders | Tokens in `colors.ts`, tested at 4.5:1 / 3:1 |
| Invisible focus | `focus-visible` ring on every control |
| Unlabelled message field, silent replies | Label and `role="log"` live region |
| Stuck after session end | Automatic new session with notice and draft kept |
| Blank Knowledge scores | `text` / `similarity` fields, "n/a" when missing |
