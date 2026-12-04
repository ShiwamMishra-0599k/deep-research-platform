# Tasks

## M0 Project foundation
- [x] Run scaffold
- [x] Fill PRD, ARCHITECTURE, DESIGN, AGENTS, CLAUDE, TASKS, PROGRESS

## M1 Locked down (private beta safe)
- [x] Refuse default/short secrets at startup (backend + compose)
- [x] Agent requires `X-Internal-Key`; remove `allow_origins=["*"]`
- [x] Unpublish 8004/5433/6379; Redis password; internal-only `/metrics`
- [x] SSRF guard for `read_webpage` and all URL fetches (+ tests)
- [x] Redis rate limits: query 5/min 50/day/user, register 5/h/IP, login 10/min/IP; global daily cap
- [x] Agent `recursion_limit` 15, 5-min timeout
- [x] Remove `?token=`; 1h JWT; `token_version` revocation + logout
- [x] Generic client errors with request ID
- [x] Manual attack check passes

## M2 Reliable
- [ ] Alembic baseline; remove `create_all`
- [ ] `asyncio.to_thread` for DDG, PyMuPDF, yfinance
- [ ] Readiness checks (DB, agent) + compose healthchecks
- [ ] Non-root Docker users; pin agent deps
- [ ] PyJWT + bcrypt replace python-jose + passlib

## M3 Product complete
- [ ] Email verification on sign-up (removes 409 "already registered" account enumeration)
- [ ] Password reset (hashed single-use 15-min token, free SMTP, no account enumeration)
- [ ] Account deletion (cascade)
- [ ] Privacy + Terms pages
- [ ] Code-split frontend (lazy Leaflet)
- [ ] Free LLM/search defaults; $0 per query verified

## M4 Tested and gated
- [ ] pytest: auth, IDOR, tokens, rate limits, SSRF, internal key, secret check
- [ ] GitHub Actions: tests, build, pip-audit, npm audit, gitleaks
- [ ] `/ponytail-review` clean

## M5 Deployed
- [ ] Caddyfile (TLS, HSTS, CSP, headers, body limit)
- [ ] Set backend `FORWARDED_ALLOW_IPS` to Caddy's address (never `*`)
- [ ] `docker-compose.prod.yml`; only 80/443 open
- [ ] Oracle Always Free VM setup doc
- [ ] Nightly `pg_dump`; restore tested
- [ ] SSL Labs A, securityheaders A

## M6 Launch
- [ ] Live smoke test + attack checklist re-run
- [ ] Logs/alerts checked; user approves public launch
