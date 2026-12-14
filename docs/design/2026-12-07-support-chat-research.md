# Support chat research (2026-12-07)

Purpose: ground the u6 redesign of the customer chat in how established support chats work
(mentor issue #17).

Method: written from general product knowledge of five widely used support chats (Q2). No new
screenshots or live sessions were taken for this note; details may differ from the current
versions of these products. Treat it as directional evidence, not a measured study.

## Products reviewed

### Intercom Messenger
- Opens on a home screen with a greeting, recent conversations and a few suggested actions.
- The composer is always at the bottom; replies stream into one conversation column.
- Agent-side tools (inbox, customer data, macros) live in a separate operator app, never in the
  customer messenger.

### Zendesk Web Widget
- A compact panel with a clear title, a short welcome and a single message field.
- Help-centre articles are suggested inline before or during a chat.
- Staff tools are in the Agent Workspace; the widget exposes none of them.

### Crisp
- A minimal chat column, large readable type and a strong brand colour for the customer's bubbles.
- When a conversation is closed, a new one starts with a short notice instead of an error.

### Help Scout Beacon
- Puts "Ask" and "Answers" side by side: suggested articles first, then the chat.
- Strong keyboard support and visible focus; the team publishes accessibility notes.

### Shopify Inbox
- Shopper chat is tied to the order: order status and tracking appear as cards in the thread.
- Quick-reply buttons ("Where is my order?") start common flows in one click.

## Patterns that recur

1. **Customer surface and operator surface are separate.** None of the five shows staff tools in
   the customer view; staff sign in to a different screen.
2. **One column, one composer.** The conversation is a single column with the composer pinned at
   the bottom.
3. **Suggested starters.** A greeting plus three to five starter prompts on the empty state.
4. **Calm typography.** A neutral sans-serif at 14-16 px, medium weight for headings, high-contrast
   body text.
5. **Brand colour on the customer's own bubbles and the primary button only.**
6. **Graceful session end.** A closed or expired conversation leads to a new one with a notice.
7. **Accessible by default.** Labelled fields, visible focus, live-region announcements for new
   messages.

## Decisions for u6

| Area | Decision | From pattern |
|---|---|---|
| Layout | Keep one chat column with the composer at the bottom; the inspector is an operator-only side drawer | 1, 2 |
| First screen | Brand strip, chat header with account picker, greeting, suggestion chips, composer; nothing else | 1, 3 |
| Operator tools | Database, Reset, MCP status and inspector only after operator sign-in (token checked by `/api/operator/status`, kept in `sessionStorage`) | 1 |
| Typography | Inter 400/500/600 self-hosted, fallback `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` | 4 |
| Colour | Brand green for user bubbles, Send and focus ring; grey text at least 4.5:1, field borders at least 3:1, all in `frontend/src/theme/colors.ts` | 4, 5 |
| Session end | On `SESSION_NOT_FOUND`, start a new session, show "Your earlier conversation ended. We started a new one." and put the unsent text back | 6 |
| Accessibility | Labels on every field and icon button, `focus-visible` ring, message list as a polite live log, axe in tests | 7 |

## Not adopted

- Help-centre article cards in the thread: the agent already cites policies in its answers.
- Order cards in the thread (Shopify): would need an API change, which u6 does not make.
