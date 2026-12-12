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

## 2026-12-05 — NVIDIA Kimi + rerank
- Search results are reranked by an NVIDIA rerank model when `NVIDIA_API_KEY` is set (skipped or kept in provider order on any failure). Tavily and Exa verified live (HTTP 200).
- Main LLM can now be Kimi (`MAIN_MODEL`) on NVIDIA's free API via one server-side module, `research_agent/llm_client.py`: 38 req/min token bucket, SDK retries (4, backoff + jitter), optional `FALLBACK_MODEL`, `reasoning_content` kept between tool turns, per-call logging with the key masked. Follow-ups use the "checker" role. OpenRouter code kept as the path when no NVIDIA key is set.
- Tests: agent 52 passing (rerank 3, llm_client 5). Frontend builds; `nvapi-`, `NVIDIA_API_KEY` and the NVIDIA URL appear nowhere in client code or the bundle.
- Live checks (NVIDIA free API, $0): Kimi streaming ok; tool call + reasoning_content round trip ok (`scripts/smoke_llm.py`); fallback `mistralai/mistral-large-4-1t-a52b` ok; rerank `nvidia/nemotron-3.5-rerank-1b` ok and ranks the relevant hit first (the 2b model has no NVIDIA endpoint: 404).
- `.env` fixes: NVIDIA and OpenRouter key values were in each other's lines (swapped back); paid `OPENROUTER_MODEL` replaced with the free default; `FALLBACK_MODEL` set.
- Not verified: full Docker stack (Docker not installed on this machine). Free-tier Kimi queue sometimes returns 503 "Overloaded"; retries + fallback cover it.

## 2026-12-05 — Docker E2E
- Rerank model set by `RERANK_MODEL` alone (URL derived). 8b vs 1b on 3 queries: same top hit on all, one 2nd/3rd swap; 1b median 762 ms vs 949 ms, so 1b stays default.
- Retry policy: 503/5xx/connection -> one retry after 1 s, then FALLBACK_MODEL; 429 -> exponential backoff + jitter (up to LLM_MAX_RETRIES). Logs show `answered_by=<model>` and masked error text.
- `OPENROUTER_API_KEY` blank: agent ready, uses Kimi + Mistral fallback. `.env` added to backend and research-agent `.dockerignore`; no `.env` or key inside images.
- Full stack up (5 services healthy), UI via Vite on 127.0.0.1:5173. E2E RBI question: 165.8 s total, answered by Mistral Large 4 on all 4 model calls because Kimi's free tier returned 503 "overloaded" each time.

## 2026-12-10 — M4 tests and CI
- pytest: added IDOR (real SQL on SQLite), sign-up rate limit, expired token. Backend 42, agent 54 passing.
- Playwright account journey passes against the Docker stack with Mailpit (no model call).
- `.github/workflows/ci.yml`: tests, build, pip-audit, npm audit, gitleaks, E2E. Not yet run on GitHub (nothing pushed).
- Audits found vulnerable PyJWT, Starlette, react-router and Vite; upgraded.
- `.gitleaksignore` covers one false positive (empty `TAVILY_API_KEY=`).
- Left in M4: `/ponytail-review`.

## 2026-12-11 — M4 closed
- Docker startup check: research-agent and the full stack came up healthy with throwaway CI settings (`docker compose up --wait`, scratchpad copy, real `.env` untouched). Stack stopped after.
- gitleaks (v8.30.1) on git history: 7 commits, no leaks. Linux (Node 22) `npm ci`, build and `npm audit --audit-level=high`: clean.
- Found by the check: the agent logged the Redis URL with its password. Now logs host, port and db only; test `research-agent/tests/test_redis_log.py`.
- Review fixes: gitleaks image pinned to `v8.30.1`; `timeout-minutes: 20` on all four CI jobs; `engines.node >=22.12` (Vite 8's minimum); E2E Mailpit poll timeout 20 s; E2E header notes the 5 sign-ups/hour limit.
- Tests: backend 42, agent 55 passing; frontend builds. `/ponytail-review` clean. CI workflow still not run on GitHub (nothing pushed).
- `.claude/rules/task-loop.md` replaced with the new commit-per-task loop.
- Next: M5 (deploy).

## 2026-12-11 — first CI run on GitHub
- Pushed `feat/kimi-main-llm`; CI ran. Backend, frontend build/audit and E2E passed. Two jobs failed: agent `pip-audit` and the gitleaks scan.
- Local clone was shallow, so my earlier "full history" scan only saw 15 commits. Now unshallowed (57 commits); gitleaks on all refs gives the same 7 findings CI reported. All 7 are test values, a placeholder password or an empty key, in old commits on other branches. Added their 7 exact fingerprints (with reasons) to `.gitleaksignore`; no path or rule ignores. The hardcoded placeholder `POSTGRES_PASSWORD` exists only on `release-readiness/ci-validation`; our `ci.yml` already generates secrets with `openssl rand`.
- orjson 3.13.0 (via langsmith and langgraph-sdk) has four advisories, PYSEC-2026-4403 to 4406. OSV shows every release from 3.11.5 to 3.13.0 is hit by at least one, and PyPI has nothing newer. **No upstream fix yet, recheck by 2027-01-11.** The agent `pip-audit` step ignores exactly these four IDs and nothing else (comment in `ci.yml`). Remove the ignores once a fixed orjson is released.
- CI actions moved to checkout/setup-python/setup-node v7 (Node 24).

## 2026-12-12 — M5 files written
- Added `deploy/Caddyfile` (HSTS, CSP, body limit 1 MB, SSE flush), `frontend/Dockerfile.prod`, `docker-compose.prod.yml` (only Caddy publishes 80/443; `FORWARDED_ALLOW_IPS` = Caddy's fixed 172.28.0.2), `deploy/backup.sh` (30-day retention), `docs/DEPLOY.md`.
- `docker compose config` and `caddy validate` pass. Not yet run on a real VM.
- Still open in M5: free SMTP relay, nightly dump + restore test, SSL Labs/securityheaders (all need the live VM and domain).

## 2026-12-12 — Anthropic models, 2 queries/day cap, prod stack proven locally
- Agent uses Claude when `ANTHROPIC_API_KEY` is set in `research-agent/.env`: Sonnet 5.5 main, Haiku 5.5 for the sub-agent (overrides deepagents' built-in `general-purpose`) and follow-ups. NVIDIA/OpenRouter stay as fallback without a key. No `temperature` is sent: Claude 5.5 rejects non-default values (first live query failed on this before any API call; test added).
- Backend `GLOBAL_QUERY_PER_DAY` defaults to 2 (all users combined, UTC day, counted per attempt, so a failed query still uses a slot). Compose passes it through.
- Prod stack run locally (`DOMAIN=localhost`, Mailpit, throwaway secrets, via Playwright on installed Chrome because Chrome blocks Caddy's internal cert): sign-up, verify, sign-in OK; one query streamed progress events through Caddy and rendered an answer with zero console/CSP errors; agent log shows Sonnet 5.5 and HTTP 200 from api.anthropic.com. Stack brought down.
- **Not proven:** a Leaflet map. `nearby_places` returned 0 results ("map service unavailable"), so no map block rendered. CSP verified separately: both `tile.openstreetmap.org` and `a.tile.openstreetmap.org` load, an unlisted host is blocked. Investigate `nearby_places` before launch.
- Prod compose bug fixed: auto-assigned IP collided with Caddy's fixed IP; `ip_range` added.
- Tests: backend 43, agent 59.

## 2026-12-12 - Map fix: nearby_places Nominatim fallback
Cause: public Overpass mirrors were down (overpass-api.de timed out; kumi.systems and private.coffee returned HTTP 200 with an HTML "open64 ... osm3s_osm_base" error page; z.overpass-api.de 502 at capacity). Nominatim geocoding, User-Agent and SSRF guard were fine. Fix: when all mirrors fail, a bounded Nominatim search (1 req/s respected) supplies the places. Test with mocked OSM responses added. Leaflet rendering in the browser still to be seen live.
