# deep-research-platform: agent notes

Shared by Claude Code, Codex, Cursor and Copilot.

## Every session
1. Read `PROGRESS.md` and `TASKS.md` first.
2. Build only what `PRD.md` allows; follow `ARCHITECTURE.md` and `DESIGN.md`. Raise conflicts before changing them.
3. Do one small task at a time, test it, then tick it in `TASKS.md`.
4. Before ending, update `PROGRESS.md`.

## Commands
| What | Command |
|---|---|
| Full stack | `docker compose up --build` (needs `.env` files from `*.env.example`) |
| Backend dev | `cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8080` |
| Agent dev | `cd research-agent && pip install -e . && uvicorn research_agent.server:create_app --factory --port 8004` |
| Frontend dev | `cd frontend && npm ci && npm run dev` |
| Frontend build | `cd frontend && npm run build` |
| Tests | `cd backend && pytest` · `cd research-agent && pytest` · `cd frontend && npm run e2e` (needs the stack up) |
| Migrations | `cd backend && alembic upgrade head`  |

## Conventions
- Errors: `raise HTTPException(status.X, "msg")`; never send `str(e)` to clients.
- Logging: `log = logging.getLogger(__name__)`; `log.exception` on failures.
- DB: `Depends(get_db)`; ownership checks via `_owned()` in routers.
- Smallest complete change (ponytail); every security guard gets a test.

## Hard restrictions
- Never edit or commit `.env` files, tokens or keys.
- Ask before deleting files or overwriting work.
- Do not add libraries or change the folder structure without recording why in `ARCHITECTURE.md`.
- No paid API calls or paid services (personal project, $0).
