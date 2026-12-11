# UI Design System & First-Screen Spec

## Design goals (addressing reviewer feedback)
1. **Calm, chat-first initial viewport:** On load, the user sees only a minimal top bar, customer selector, centered welcome message, 4 quick suggestion chips, and the composer. No permanently open debug sidebar or cluttered tables.
2. **Progressive disclosure for demos:** After operator sign-in, clicking **Inspector** in the top bar opens `InspectorDrawer` (400px right pane) showing the live `FlowDiagram` (`Triage → Policy agent → Checker`), `TimelineTab`, `KnowledgeTab` (pgvector RAG passages), and `AccountTab`.
3. **Color & typography:**
   - Primary brand accent: `#2f5a46` (`bg-brand`), soft tint `#eef4f0` (`bg-brand-soft`).
   - Neutral surfaces: `stone-50` canvas, `white` cards/headers, `stone-200` 1px borders.
   - Font stack: self-hosted `Inter` body + monospace for order IDs and DB table values.
4. **Component hierarchy:** Every UI concern lives in its own <150-line component under `frontend/src/components/{layout,chat,inspector,operator}`.
