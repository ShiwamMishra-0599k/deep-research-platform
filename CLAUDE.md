# deep-research-platform (Lumen)

@AGENTS.md

## Overview
Public AI deep-research web app: users sign up, ask questions, and get streamed, sourced answers as typed blocks. Being hardened for production launch (see TASKS.md milestones M0–M6). Personal project: $0 budget.

## Tech stack
React 18 + Vite + TS + Tailwind (frontend) · FastAPI + SQLAlchemy + Postgres + Alembic (backend) · FastAPI + LangGraph + Redis (research-agent) · Docker Compose · Caddy · GitHub Actions.

## Commands
See AGENTS.md.

Coding rules live in `.claude/rules/`. Personal overrides go in `CLAUDE.local.md`. Keep this file under 200 lines.
