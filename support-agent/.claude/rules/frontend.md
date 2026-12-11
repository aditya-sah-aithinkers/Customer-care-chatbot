---
paths:
  - "frontend/**"
---

# Frontend Rules

- Use React + TypeScript strict mode (`tsc --noEmit` must pass cleanly).
- Keep components small and single-purpose under `src/components/{layout,chat,inspector,operator}/`.
- All API calls and SSE parsing stay inside `src/api/client.ts` and `src/hooks/`.
- Preserve the clean chat-first first screen: the Agent Inspector drawer starts collapsed (`inspectorOpen = false`) so the UI never overwhelms first-time visitors.
- Do not add raw inline styles or monolithic files; use Tailwind utility classes and shared types from `src/types/api.ts`.
