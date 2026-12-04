# Progress

## 2026-12-03
- Audited codebase: not production-ready (no rate limits, open agent, SSRF, default secrets, token in URL, error leakage, no tests/CI/migrations).
- Agreed milestone plan M0–M6 (see TASKS.md).
- M0 done: scaffold run, planning docs filled from real code.
- Next: M1 (security lockdown). Awaiting user go-ahead.

## 2026-12-03 (M1)
- M1 done. Backend: required strong secrets (startup refuses weak/default; errors hide input), Redis limits (query 5/min 50/day per user, 500/day global, register 5/h/IP, login 10/min/IP, failed logins 10/15min per email+IP and 100/h per email, reset on success), jti tokens 1h + logout revocation, header-only tokens, timing-safe login, generic errors with ref id. Agent: X-Internal-Key on /research and /metrics, no CORS, SSRF guard (IP pinning, redirect re-check, NAT64, 20 MB/30 s caps), 15 steps / 300 s budget, generic errors. Compose: required secrets, Redis password, all ports 127.0.0.1.
- Tests: backend 21, agent 30, all passing. Live Docker attack checklist (14 checks) all passed; live research queries not run ($0 rule; covered by unit tests).
- Existing dev DB kept; its password rotated to the new root `.env` value.
- Incident: root `.env` vanished once mid-session (cause unknown, no hook found); restored from running containers. Keep a copy of `.env` outside the repo.
- Next: M2 (Alembic, async offloading, readiness, non-root images, PyJWT/bcrypt).

## 2026-12-04 (M2)
- Committed M0+M1 on branch `hardening/m0-m1` (`.env` files verified ignored; staged diff scanned, no secrets).
- M2 done. Alembic baseline `0001` (matches models: `alembic check` clean on a fresh DB); backend image runs `alembic upgrade head` on start; existing dev DB stamped, data kept. PyJWT + bcrypt (old `$2b$` hashes still verify; tokens must carry exp/jti/sub). DDG, Wikipedia, PyMuPDF, yfinance moved off the event loop. `/health/ready` checks DB, Redis, agent (503 + no details on failure). Images: non-root, read-only FS, healthchecks; backend waits for a healthy agent. Agent deps pinned in `requirements.lock`.
- Tests: backend 24, agent 30. Live: ready ok, uid 10001, read-only FS, register/login/logout with new libs.
- Next: M3 (password reset, email verification, account deletion, legal pages, free model defaults).

## 2026-12-04 (M3)
- M3 done. Email verification (unverified accounts can't sign in; existing accounts grandfathered by migration 0002). Sign-up, resend and forgot-password return the same 202 for any email (enumeration closed; timing equal, ~0.5 s both paths). Password reset: 15-min single-use link, ends all sessions. Account deletion with password confirm (cascade). Terms + Privacy pages (placeholders in `frontend/src/lib/legal.ts` for M6). Leaflet and rare pages lazy-loaded. Free model default `google/gemma-4-31b-it:free`; agent refuses paid models unless `ALLOW_PAID_MODELS=true`; follow-ups use the same model.
- Tests: backend 33, agent 38 (incl. off-event-loop tests for DDG, PyMuPDF, Wikipedia, yfinance). Frontend type-check + build clean.
- Live Docker (Mailpit): 12/12 flow checks passed (identical sign-up responses, no user text in mail, verify once, reset ends sessions, delete removes user + conversations, no raw tokens in Redis); paid model refused at startup.
- Not done: live research query ($0 check) - `research-agent/.env` has only the placeholder OpenRouter key. Browser click-through of new pages not done (added to M4 as Playwright E2E).
- Incident: a script wrote TASKS.md with the Windows default encoding and emptied it; restored from git. Scripts now write UTF-8.
- Next: M4 (CI, E2E, audits).

## 2026-12-04 — live $0 query
- First live research query passed on a free model; OpenRouter usage stayed $0 (key has a $0 credit limit).
- Fixed: Wikipedia fallback imported an uninstalled `wikipedia` package (now uses Wikipedia's search API via httpx); step cap counted graph steps, not model calls (recursion_limit = 2*AGENT_MAX_STEPS+1); prompt had no stop rule, so failed searches looped until the budget ran out.
- Open: keyless DuckDuckGo search is bot-blocked (HTTP 202) from this network, and the Exa key returns 401, so web_search finds nothing. Needs a free Tavily or Exa key. `google/gemma-4-31b-it:free` returned 429 (provider busy); `nvidia/nemotron-3-ultra-550b-a55b:free` worked.
