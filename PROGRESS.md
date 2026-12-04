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
