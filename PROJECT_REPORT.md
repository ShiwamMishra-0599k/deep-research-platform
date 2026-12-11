# Lumen Deep Research Platform: End-to-End Report

Last updated: 2026-12-11. Branch: `feat/kimi-main-llm`. Budget: **$0** (personal project).

This file is a single-page summary of the whole project. The detailed sources are `PRD.md`, `ARCHITECTURE.md`, `DESIGN.md`, `TASKS.md` and `PROGRESS.md`. If this file and those disagree, those win. (`docs/PROJECT_OVERVIEW.md` is an older snapshot from 2026-12-02 and is out of date.)

---

## 1. What the project is

Lumen is a public web app for AI-assisted deep research. A user signs up, asks a question in a chat, and gets a **streamed, sourced answer**. The answer arrives as typed blocks: markdown, tables, insight cards and a map. Sources and follow-up questions come with it.

Behind the chat is a tool-using research agent. It searches the web, reads pages and PDFs, and looks up Wikipedia, news (RSS), places (OpenStreetMap) and market prices. It then writes a cited answer. If a query is ambiguous it asks a clarifying question first.

**Intended users:** individual researchers, students and analysts using a self-serve public site.

## 2. Problem statements

**Product problem**
- Getting a researched, sourced answer today means juggling about ten tabs: search, news, maps, markets, PDFs.
- Lumen puts that in one conversation, with sources shown and history saved.

**Engineering problem (the real work right now)**
- The first version was a working prototype, not a safe public service. The audit on 2026-12-03 found:
  - no rate limits
  - an open agent endpoint
  - SSRF risk (the agent could be made to fetch internal addresses)
  - default secrets
  - a token in the URL
  - leaked error text
  - no tests, CI or database migrations
- The project is now being hardened to a production-ready public launch.

**Constraint problem: $0**
- A public app with an LLM can create real bills if abused.
- The rule is: free LLM and search tiers only, hard caps per user and globally, and the app refuses to start with a paid model.
- Free tiers are unreliable. They return 429 and 503 errors and get bot-blocked, so the agent has to cope with that.

## 3. Scope

**In scope (from PRD.md)**
1. Email and password account: register, login, logout, password reset, delete account.
2. Conversations: create, rename, delete, list, persistent history.
3. Live-streamed research query: progress checkpoints, then typed blocks, sources and follow-ups.
4. Clarifying question for ambiguous queries.
5. Privacy policy and Terms pages.

**Out of scope:** payments, teams or sharing, OAuth login, mobile apps, file uploads.

**Non-functional targets**
- **Security:** OWASP Top 10 covered. No SSRF, IDOR, token leakage or default secrets. Every guard has a test.
- **Cost:** $0 to run.
- **Limits:** 5 queries/min and 50/day per user. The agent gets at most 15 steps and 5 minutes per query.
- **Availability:** single VM, nightly DB backup, restore tested.
- **Privacy:** store only email, name, password hash and conversations. Deleting an account removes all of it.

## 4. Technical approach

### 4.1 Architecture

```
Browser --HTTPS--> Caddy (TLS, headers, static frontend)
                     | /api
                     v
              backend (FastAPI :8080) --> Postgres 16
                     | X-Internal-Key, internal network only
                     v
              research-agent (FastAPI + LangGraph :8004) --> Redis 7 (cache, rate limits)
                     |
                     v  public internet only (SSRF guard)
              LLM (NVIDIA/OpenRouter) · search (Exa/Tavily/DDG) · Jina · Wikipedia · OSM · RSS · prices
```

| Service | Stack | Role |
|---|---|---|
| frontend | React 18, Vite, TypeScript, Tailwind, Zustand, Leaflet | UI. Token sent in the `Authorization` header. Streaming via SSE. |
| backend | FastAPI, SQLAlchemy 2, Postgres, Alembic, PyJWT, bcrypt | Auth, conversations, and an SSE proxy that saves messages. |
| research-agent | FastAPI, LangGraph, LangChain, Redis, httpx, PyMuPDF | Runs the tool-using agent and streams checkpoint, block, clarification, error and done events. |

Why three services: the agent is heavy (LangChain, PyMuPDF) and is kept isolated from user data.

**Data model:** `User` has many `Conversation`s, which have many `Message`s. Messages hold role, content, typed `blocks` (JSONB), sources and follow-ups.

### 4.2 Security strategy (defence in depth)

Five trust boundaries, each enforced and tested:

1. **Internet to Caddy:** only ports 80 and 443 are exposed in production.
2. **Caddy to backend:**
   - JWT, HS256, 1-hour life, with `token_version` revocation and a `jti` on each token.
   - Tokens are accepted from the header only, never the URL.
   - Rate limits live in Redis and fail closed (503) if Redis is down.
   - Limits:
     - query: 5/min, 50/day per user, 500/day global
     - register: 5/h per IP
     - login: 10/min per IP, plus failed-login lockouts per email and IP
3. **Backend to agent:** shared `INTERNAL_API_KEY` (constant-time check), internal Docker network, no published port, no wildcard CORS.
4. **Agent to internet:** an SSRF guard that:
   - rejects non-http(s) URLs and private, loopback, link-local and metadata addresses
   - pins the validated IP (blocks DNS rebinding)
   - re-checks every redirect
   - caps size (20 MB) and time (30 s)
5. **Data stores:** Postgres and Redis are internal-only with passwords. The app refuses to start with weak or default secrets.

Further measures:
- Account enumeration is closed: sign-up, resend and forgot-password all return the same 202.
- Email verification and password reset use random one-time links. Only a SHA-256 hash is stored in Redis, and the link is consumed with `GETDEL`. The token sits in the URL fragment so it never reaches server logs.
- A password reset ends all existing sessions.
- Clients get generic errors with a request ID, never `str(e)`.
- Containers run as non-root (uid 10001) with a read-only filesystem, tmpfs `/tmp` and no-new-privileges.

### 4.3 The $0 strategy

- The agent refuses any model whose id does not end in `:free` unless `ALLOW_PAID_MODELS=true`. This is enforced at startup, not by convention.
- The main LLM is **Kimi on NVIDIA's free API**, called only from the research-agent container through one module, `llm_client.py`. It provides:
  - a 38 req/min token bucket
  - SDK retries with backoff and jitter
  - an optional `FALLBACK_MODEL` (Mistral Large)
  - `reasoning_content` kept between tool turns
  - masked-key logging
- **Retry policy:** a 503 or connection error gets one retry after 1 s, then falls back. A 429 gets exponential backoff.
- OpenRouter is kept as the path when no NVIDIA key is set.
- Search results are reranked by `nvidia/nemotron-3.5-rerank-1b`. It was chosen over the 8b model because it had the same top hit on 3 of 3 queries and was faster (762 ms vs 949 ms median). The 2b model has no NVIDIA endpoint (404). On any failure the original provider order is kept.
- Search providers: Tavily and Exa, verified live. Keyless DuckDuckGo is bot-blocked from this network.
- The API key is server-side only. It was checked that `nvapi-` and the NVIDIA URL appear nowhere in the frontend bundle, and the built images contain no `.env` files.

### 4.4 Reliability
- Alembic migrations replace `create_all`, and the backend container runs `alembic upgrade head` on start.
- Blocking libraries (DuckDuckGo, PyMuPDF, yfinance, Wikipedia) run off the event loop.
- `/health/ready` checks the database, Redis and the agent. Compose healthchecks are in place.
- Agent dependencies are pinned in `requirements.lock`.

### 4.5 Testing and CI
- **pytest:** backend 42 tests, agent 54 tests. They cover auth, IDOR (conversation ownership), tokens, rate limits, SSRF, the internal key and the secret check.
- **Playwright E2E:** the account journey (sign-up, verify, sign-in, reset, delete) against the Docker stack, with Mailpit catching mail. It makes no model call.
- **GitHub Actions** (`.github/workflows/ci.yml`): backend tests and `pip-audit`, agent tests and `pip-audit`, `gitleaks`, and a frontend build plus `npm audit` plus E2E.
- **Dependency upgrades to clear audits:** FastAPI 0.166 (with Starlette 1.x), PyJWT 2.15, react-router-dom 7, Vite 8.

## 5. What has been done

| Milestone | Status | What it delivered |
|---|---|---|
| M0 Foundation | Done | Scaffold, PRD, architecture, design, task list |
| M1 Locked down | Done | Secrets check, internal key, SSRF guard, rate limits, token revocation, generic errors, 14-check live attack run passed |
| M2 Reliable | Done | Alembic, off-loop blocking calls, readiness checks, non-root images, PyJWT and bcrypt |
| M3 Product complete | Done | Email verification, password reset, account deletion, Privacy and Terms pages, code-split frontend, free-model guard; a live query cost $0 |
| Kimi + rerank | Done (on branch) | NVIDIA Kimi as main LLM, rerank, retry and fallback policy, tested through the Docker stack |
| M4 Tested and gated | Done (committed locally, not pushed) | IDOR, rate-limit and expired-token tests; Playwright E2E; CI workflow; audit fixes; `.gitleaksignore` for one false positive |

**Verified in the latest session (2026-12-11):** the frontend production build passes with the `vite.config.ts` change, and `npm audit` reports 0 vulnerabilities. Both ran on Windows.

## 6. What is left

**M4 (closed 2026-12-11)**
- [x] research-agent startup with placeholder CI settings: full stack healthy.
- [x] Final `gitleaks` scan (v8.30.1): no leaks in 7 commits.
- [x] Frontend install, build and audit on Linux (Node 22): clean.
- [x] `/ponytail-review` clean. It also found the Redis password in the agent log, now fixed.
- [ ] Push, then watch the first real GitHub Actions run. M4 is committed locally only, so the CI workflow has not run on GitHub yet.

**M5 Deployed**
- [ ] Caddyfile: TLS, HSTS, CSP, security headers, body-size limit.
- [ ] Free SMTP relay for production (Brevo free or a Gmail app password), with `SMTP_*`, `MAIL_FROM` and `APP_BASE_URL` set and SPF/DKIM on the domain.
- [ ] Backups: deleted data must be gone within 30 days (a Privacy Policy promise).
- [ ] Set `FORWARDED_ALLOW_IPS` to Caddy's address (never `*`).
- [ ] `docker-compose.prod.yml`, with only 80 and 443 open.
- [ ] Oracle Always Free VM setup doc.
- [ ] Nightly `pg_dump`, with a restore actually tested.
- [ ] Target A on SSL Labs and securityheaders.com.

**M6 Launch**
- [ ] Fill the legal placeholders in `frontend/src/lib/legal.ts` (operator, contact email, governing law) and have the Terms and Privacy pages reviewed.
- [ ] Live smoke test and re-run the attack checklist.
- [ ] Check logs and alerts, then get the owner's approval for public launch.

**Other open items**
- A job-notification email update is blocked until the template is supplied.
- Code-split the main frontend bundle (about 548 kB; Vite warns above 500 kB). This is optional.

## 7. Plans and strategy

1. **Close M4:** run the two Docker-dependent checks, do the review pass, commit in small steps and push so CI runs on GitHub.
2. **Review the upgrades before merging.** The FastAPI, Starlette, PyJWT, react-router and Vite upgrades are bigger than the test additions, and the `package-lock.json` diff is large.
3. **M5 deploy:** a single Oracle Always Free VM, Caddy for automatic HTTPS, Docker Compose in production, with backups and a restore test before any traffic.
4. **M6 launch:** legal review and a final attack checklist, then public launch only on the owner's explicit approval.
5. **Keep the $0 rule as code, not policy:** the paid-model guard, per-user and global caps, and a $0 credit limit on the OpenRouter key.

**Working method:** small tasks, each tested and ticked in `TASKS.md`, and `PROGRESS.md` updated at the end of every session. Every security guard gets a test. No new library without a row in `ARCHITECTURE.md`.

## 8. Known risks and honest caveats

- **Free-tier Kimi is often overloaded (503).** In the one full end-to-end run, all 4 model calls were answered by the Mistral fallback and the query took 165.8 s. The retry and fallback policy covers this, but latency and answer quality on free tiers are not guaranteed.
- **Free model availability can change** (429 and 503 responses seen on several models), and so can search availability (DuckDuckGo blocked).
- **CI has not run on GitHub yet.** Local and container test runs pass (backend 42, agent 54), but the workflow itself is unproven.
- **The Playwright E2E covers the account flow only.** It does not exercise a real model-backed research query.
- **Past incidents to guard against:**
  - The root `.env` vanished once mid-session (cause unknown). Keep a copy outside the repo.
  - A script wrote `TASKS.md` in the Windows default encoding and emptied it. Scripts must write UTF-8.
- **Memory:** the Docker stack plus a Linux CI rehearsal drove the dev machine to critically low memory. Run the Docker checks one at a time.
- **Legal pages are placeholders** until M6. The app should not be launched publicly before that.
