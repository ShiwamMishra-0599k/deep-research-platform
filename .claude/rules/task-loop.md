# Task loop rules (how Claude works on Lumen)

The owner only supervises and approves. Everything else in this loop is your job.

## One task at a time
- Work on ONE task: the first unchecked item in TASKS.md, current milestone first.
- Stay on the current branch (now `feat/kimi-main-llm`). Don't create, switch, rebase or merge branches unless I ask.
- Commit after each finished task: small commits, clear messages. Never push and never merge into `main`. I do those.
- Never deploy, never touch a production server, and never do any M6 launch step. Those need my explicit approval.

## Safety rules (from past incidents)
- Never delete, move or overwrite `.env`. Never print, log or commit secrets.
- Any script that writes a file must write UTF-8. (TASKS.md was emptied once by a non-UTF-8 write.)
- Run Docker checks one at a time and stop the stack when done. Never run the Docker stack and a Linux CI rehearsal at the same time. (The PC ran out of memory.)
- Keep the $0 rule: never set `ALLOW_PAID_MODELS=true`, never weaken the paid-model guard, never loosen the rate limits or caps.
- Every new or changed security guard gets a test. Never delete, skip or weaken a test to make it pass.
- No new library without first adding a row to ARCHITECTURE.md.
- In tests, mock the model API so tests don't spend free-tier calls.
- If something is unclear or risky, or needs something you can't reach (Docker not running, no network), stop and ask me.

## End of every task (a separate manager chat reviews your work)
The owner reviews and approves from a separate Claude chat. That chat reads this repo, reviews
your commits, and types the next prompt into this terminal after the owner approves.

When a task is finished:
1. Run the tests, tick the task in TASKS.md, add one line to PROGRESS.md, and commit.
2. Reply with this short report:
   ## Done
   - What changed (3 to 5 plain bullets)
   - Tests: passed or failed
   - Commit: <short hash>
   ## Blocked or open questions
   (or "None")
3. Then STOP. Do not review your own work, do not suggest or start a next task,
   and do not ask any question with a menu. Just wait for the next prompt typed here.
4. If you get stuck mid-task and need a decision, write "NEEDS DECISION:" and the question, then stop.
