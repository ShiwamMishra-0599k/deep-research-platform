# Architecture

```
Browser ──HTTPS──► Caddy (TLS, headers, static frontend)
                     │ /api
                     ▼
              backend (FastAPI :8080) ──► Postgres 16
                     │ X-Internal-Key, internal network only
                     ▼
              research-agent (FastAPI + LangGraph :8004) ──► Redis 7 (cache, rate limits)
                     │
                     ▼ public internet only (SSRF guard)
              LLM (OpenRouter) · search (Exa/Tavily/DDG) · Jina · Wikipedia · OSM · RSS · prices
```

## Components
| Service | Path | Stack | Role |
|---|---|---|---|
| frontend | `frontend/` | React 18, Vite 5, TS, Tailwind, Zustand, react-markdown, Leaflet | UI; auth token in `Authorization` header; SSE via `@microsoft/fetch-event-source` |
| backend | `backend/app/` | FastAPI, SQLAlchemy 2, Postgres (psycopg 3), Alembic, JWT, bcrypt | Auth, conversations, SSE proxy that persists messages (`routers/research.py`) |
| research-agent | `research-agent/src/research_agent/` | FastAPI, LangGraph, LangChain, Redis, httpx, PyMuPDF | Runs tool-using agent, emits checkpoint/blocks/clarification/error/done SSE events |

## Data model (backend/app/models.py)
`User(id, email, name, password_hash)` → `Conversation(id, user_id, title, created_at, updated_at)` → `Message(id, conversation_id, role, content, blocks JSONB, sources, follow_ups, created_at)`.

## Security boundaries
1. Internet → Caddy: only 80/443 exposed.
2. Caddy → backend: JWT (HS256, 1h, `token_version` revocation), rate limits in Redis.
3. backend → agent: shared `INTERNAL_API_KEY`, internal Docker network, no published port.
4. agent → internet: URL guard rejects non-http(s), private/loopback/link-local/metadata IPs, re-checks each redirect, size/time caps.
5. Postgres/Redis: internal network, passwords from env; app refuses to start with defaults.

## Decisions
| Decision | Why |
|---|---|
| Keep 3 services | Agent is heavy (LangChain/PyMuPDF) and isolated from user data |
| Rate limits + token revocation in existing Redis (`backend/app/limits.py`) | ~50 lines; only adds the `redis` client to the backend. Fails closed (503) if Redis is down |
| SSRF guard pins the validated IP (`research-agent/.../infrastructure/url_guard.py`) | Blocks DNS rebinding; each redirect re-checked |
| Test-only deps: `fakeredis`, `pytest` (backend `requirements-dev.txt`) | Redis-backed limits tested without a server |
| PyJWT + bcrypt replace python-jose + passlib | Both old libs are unmaintained |
| Alembic replaces `create_all` | Safe schema changes on live data; container runs `alembic upgrade head` before serving |
| Agent deps pinned in `research-agent/requirements.lock` (from a Linux build) | Reproducible images; pyproject keeps loose ranges for dev |
| Email via stdlib `smtplib` (`backend/app/mailer.py`), sent from `BackgroundTasks` | No new dependency; sending never changes response time or content. Bodies are fixed templates with no user text |
| Mailpit (`axllent/mailpit`) in dev compose | Free local mail catcher; dev email never leaves the machine |
| One-time links: random token, SHA-256 stored in Redis, `GETDEL` | Single use, expiring (verify 24 h, reset 15 min); a Redis dump yields no working link. Token is in the URL fragment so it never reaches server logs or Referer |
| Sign-up, resend and forgot-password always return the same 202 | Closes account enumeration; per-address mail cap (3/h) stops mail-bombing |
| `users.tokens_valid_after` | Password reset ends every existing session |
| Agent refuses non-`:free` models unless `ALLOW_PAID_MODELS=true` | Enforces the $0 rule at startup, not by convention |
| Containers: non-root uid 10001, read-only root FS, `/tmp` tmpfs, no-new-privileges | A compromised process cannot modify the image or escalate |
| Caddy for TLS | Automatic HTTPS, one config file |
| Oracle Always Free VM | $0 host that fits all services |

Adding a library or changing folder structure requires a row in this table.

## LLM provider (added 2026-12-05)
All model calls go through `research-agent/src/research_agent/llm_client.py`. If `NVIDIA_API_KEY` and `MAIN_MODEL` are set, the agent and follow-ups use NVIDIA's OpenAI-compatible endpoint (Kimi, roles: writer, checker); otherwise OpenRouter, then OpenAI (opt-in). The key is read only by the research-agent container; the browser talks to our backend only. Reasoning text and internal prompts are never streamed to the client. No new dependency: `langchain-openai` is already installed.

## M4 dependency changes
- `@playwright/test` (frontend dev): browser E2E of the account journey.
- Security upgrades for the CI audit gate: FastAPI 0.166.0 (Starlette 1.x), PyJWT 2.15.0, react-router-dom 7, Vite 8 with plugin-react 6.
