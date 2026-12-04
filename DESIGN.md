# Design

Existing dark "ink" theme; keep it. Source of truth: `frontend/tailwind.config.ts`, `frontend/src/index.css`.

## Tokens
- Fonts: Inter (body), Space Grotesk (display), JetBrains Mono (code).
- Colors: `ink-950 #070711` … `ink-600 #2a2a4a` backgrounds; violet → pink accent gradient.

## Screens
- `pages/Login.tsx`, `pages/Register.tsx`: centered card.
- `pages/Chat.tsx`: `ConversationSidebar` + `ChatPanel` (`MessageBubble`, `CheckpointTrail`, `ChatInput`).
- To add (M3): Forgot password, Reset password, Account settings (delete account), Privacy, Terms. Reuse the login card layout.

## Answer blocks (`components/blocks/`)
`markdown`, `data_table`, `insight_cards`, `leaflet_map`, fallback. New block types need a matching Pydantic schema in `research-agent/.../blocks/schemas.py`.

## Rules
- Markdown is rendered without raw HTML (keep it that way: no `rehype-raw`, no `dangerouslySetInnerHTML`).
- Errors shown to users are generic plus a request ID.
- Keyboard accessible forms, visible focus, WCAG AA contrast.
- Leaflet map lazy-loaded (M3 bundle split).
