# CLAUDE.md

Guidance for Claude (and anyone working with Claude) on this repository. Every session reads all of this file, so keep it short. Status lives in `UI-PRIVACY-SECURITY-PLAN.md` and `CHANGELOG.md`, not here.

## What this project is
A school management Progressive Web App for students, attendance, exam marks, fees, scorecards and transport. Long-term goal: staff, parents and Hindi/English support. Backend: FastAPI + SQLAlchemy 2 (async) + SQLite + Alembic. Frontend: TypeScript + Vite (no framework) + SCSS. Python 3.13.

**The repo is public on purpose, with fake data only.** Never commit real student data, phone numbers, passwords, tokens or `.env` files. Demo data is clearly fictional (admission numbers start `DEMO-`).

## Where the plan is
- Status and next work: `UI-PRIVACY-SECURITY-PLAN.md` (see its Progress section; epics #71 to #79, Refactoring #165, Testing #173 and School setup and administration #183; issue keys SEC-, PRV-, STU-, DSH-, TRN-, RPT-, UX-, DOC-, REF-, TST-, ADM-). Phases and tasks: `ROADMAP.md` and issues #21 to #41. What shipped: `CHANGELOG.md`. Do not copy status into this file.
- Security and privacy issues come before UI redesign. `.github/copilot-instructions.md` holds the rules for those issues; security design notes are in `docs/security/`.
- `.github/issue-data/*.json` keep the texts of the issues made earlier. No workflow reads them any more: the issue-making workflows were removed (#196), so new issues are not added there. Create a new issue with `gh issue create`: start the body with `<!-- GEA-ROADMAP:KEY -->`, end it with an `**Epic:** #N` line, then link it as a sub-issue (`gh api -X POST repos/apilpal/GEA/issues/EPIC/sub_issues -F sub_issue_id=ID`, where ID is `gh api repos/apilpal/GEA/issues/N --jq .id`) and set its type to Task. Check the existing titles first so nothing is duplicated.
- If the code, the tests or the owner disagree with the plan text, ask the owner; do not guess.
- The AI Chat feature was removed (#152). Do not add it back without a written school decision.
- The old documentation set was removed because it was out of date (it is in git history). Do not restore it unchecked. Keep `README.md` accurate.
- Documentation-only changes must not touch the database or application code. Keep public docs, screenshots and examples school-neutral: no real institution name, location or student details. The School Name setting is only a placeholder and the print/export header hard-codes a name in `frontend/src/ts/services/export-tools.ts`, so do not call institution identity configurable until it is saved and used everywhere, including print/export.

## How we work
- **One issue, one branch, one PR**, named like `phase2-marks-33`, with `Closes #N` in the PR description. Keep PRs small and squash noisy commits before pushing.
- The owner and a friend both work **from phones in Termux** and often get changes as `.patch` files (`git am`). Give Termux commands in small copy-paste blocks, one task per block, and say what output to expect.
- Say plainly what was and was not run. If tests could not be run, say so and ask for the result before calling something done.
- Plain, short language. Money is shown in rupees (₹), whole numbers.

## Spend fewer tokens
- Start from the issue number: read the issue, then the one rules file in `backend/src/services/` and its test in `backend/tests_school/`. Use `grep -n` on `ROADMAP.md`, the plan and `CHANGELOG.md` instead of reading them whole.
- Open big files by range: `grep -n` first, then view a line range (for example `frontend/index.html`, `frontend/styles.css`, `page-managers/*-manager.ts`, Alembic revisions).
- Do not open `pnpm-lock.yaml`, `package-lock.json`, `styles.css.map`, `styles.min.css`, `logs/`, `frontend/__tests__`, or the old test, debug and mock files in the roots of `backend/` and `frontend/` (not used).
- Run the one test file you changed (`python -m pytest tests_school/test_x.py -q --noconftest`), the full suite once before the PR, and end noisy commands with `| tail -20`.
- Reply with the result and the next step, not file contents. Show `git diff --stat`, not whole diffs. No recaps of earlier turns.

## Commands (run from the repo root unless noted)
```
bash scripts/termux-setup.sh        # first time only
pnpm dev                            # backend (8000) and frontend (5173) together
pnpm seed-school                    # demo school data (521 students). Never run `pnpm seed` after it: it adds 75 old sample students
pnpm backup / pnpm restore          # SQLite backup and restore
cd backend && source .venv/bin/activate
python -m pytest tests_school -q --noconftest --ignore=tests_school/test_token_refresh.py   # the real test suite, about 1 to 2 minutes
```
Only `backend/tests_school/` is maintained. Other older tests under `backend/` are not used. Always pass `--noconftest`.

## Where the detailed rules are
- Working in `backend/` (routers, services, models, Alembic, tests): read `backend/CLAUDE.md` first.
- Working in `frontend/` (pages, styles, content security policy, money formatting): read `frontend/CLAUDE.md` first.
- Claude Code loads these files when you work in those folders; otherwise open them yourself. The business rules below apply to both.

## Rules that must not be broken
- Money is a whole-rupee integer. Payments are never edited or deleted: a wrong one is reversed by a new negative row linked to the original (admin only, with a reason). Receipt numbers are unique and never reused. Invoice status is derived, never stored.
- Marks: 0 up to the maximum of the part, at most 2 decimals. Absent is "AB" (no mark plus an absent flag), **never zero**, and AB and not-yet-entered marks are left out of totals and percentages. Maximums: Terminal 40, Half-yearly 60, Annual 100; classes 6 to 8 have two papers for Hindi, English and Maths.
- Attendance: one row per student per date, present/absent/late/leave, no Sundays or holidays, late counts as present, leave is left out of the rate. A teacher can mark only their own class, today and 2 days back.
- Bulk saves are atomic: any invalid row rejects the whole request and nothing is written.
- No pass or fail is shown anywhere until the school decides the pass mark.

## Pitfalls we already hit
- On Termux there is no network for package installs inside tool sessions, and some packages (`httpx2` for `test_token_refresh.py`) may be missing. Do not add heavy dependencies.

## Open decisions (ask the owner, do not guess)
Pass mark and whether every subject must be passed (the Analytics bucket limits 75, 50 and 33 percent in `analytics_rules.py`, and the note limits in `diagnostic_rules.py`, are assumed until then); the holiday list; advance payment for the whole year; the exact subject list per class group and whether oral/activity papers carry marks; section and teacher assignments (class teacher, subject teachers, linking teachers to logins); the real split of the 40 and 60 marks between part I and II (assumed even).
Not planned yet: the monthly invoice generator (the demo data has invoices).
