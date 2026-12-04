# PRD: Lumen Deep Research Platform

## Problem
People need researched, sourced answers (web, news, places, markets) in one chat, not ten tabs.

## Users
Individual researchers, students and analysts using a public web app. Self-serve sign-up.

## Core features (in scope)
1. Email + password account (register, login, logout, password reset, delete account).
2. Conversations: create, rename, delete, list; history persists.
3. Research query streamed live: progress checkpoints, then typed blocks (markdown, tables, insight cards, map), sources, follow-ups.
4. Clarifying question when a query is ambiguous.
5. Privacy policy and terms pages.

## Non-functional requirements
- **Security:** OWASP Top 10 covered; no SSRF, IDOR, token leakage or default secrets; every guard has a test.
- **Cost:** $0 to run. Free LLM/search tiers by default; per-user and global daily caps so abuse cannot create bills.
- **Limits:** 5 research queries/min and 50/day per user; agent ≤15 steps, ≤5 min per query.
- **Availability:** single VM, nightly DB backup, restore tested.
- **Privacy:** store only email, name, password hash, conversations. Deletion removes all of it.

## Out of scope
Payments, teams/sharing, OAuth login, mobile apps, file uploads.

## Success criteria
Public launch with M6 checklist passing (see TASKS.md); zero paid API spend.
