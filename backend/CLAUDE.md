# backend/CLAUDE.md

Backend rules for Claude. Read the root `CLAUDE.md` first: the business rules, commands and how we work are there and apply here.

## Code map
- `backend/src/main.py` creates the app and registers routers. A new router must be added in **both** `main.py` and `src/api/v1/routers/__init__.py`.
- `backend/src/api/v1/routers/` thin endpoints (attendance, marks, fees, scorecards, students, ...). `backend/src/services/` holds rules as **pure functions** with no database (`marks_rules.py`, `fee_rules.py`, `scorecard_rules.py`) so they are easy to test and to change.
- Models: `backend/src/core/models/models.py` (students, users, drivers) and `school_models.py` (years, classes, subjects, attendance, exams, scores, invoices, payments). Shared `Base`.
- Roles: `UserRole` (admin, teacher, accountant = "Office Clerk", driver, student, parent). Use `check_permissions([...])`, `require_admin`, `require_teacher_or_admin`. **Authorization must be enforced in the backend**; hiding a button is not enough.
- Operations (#40): `core/ops_log.py` is the only way to write `logs/ops.log` (a fixed list of fields, never student data), `core/ops_middleware.py` logs failed requests, `services/backup_service.py` is the daily backup (env `DAILY_BACKUP_ENABLED`, `DAILY_BACKUP_HOUR`, default 2). Do not add fields to the ops log.
- CSV exports: every cell goes through `safe_cell` (formula safety), marks use `marks_cell` (AB never zero).

## Database
Database changes go through Alembic (`backend/alembic/versions`, current head `0003_auth_tables`). Never edit an old revision; add a new one. SQLite needs batch mode (already configured).

## Pitfalls we already hit
- **Never read ORM attributes after `await db.commit()`.** The app's session expires objects on commit, and touching one triggers a lazy load that fails with `MissingGreenlet` (it looked like a random "Failed to fetch"). Copy the values you need into plain variables before committing. Tests must use the app's default session settings (`async_sessionmaker(engine)` without `expire_on_commit=False`) so this is caught.
- SQLite foreign keys are not enforced by the app (`PRAGMA foreign_keys` is off); do not rely on them to reject bad data.
- Running Alembic (as the tests do) switches off existing loggers; re-enable a logger inside a test if you assert on its log lines.

## Tests: what a new endpoint needs
Follow `tests_school/test_marks_api.py`: a temp SQLite file migrated with Alembic, the router mounted on a small FastAPI app, `get_current_active_user_from_any_source` overridden per role. Cover: the happy path, every rule above that applies, each role (allowed and 403), anonymous access, invalid input leaving nothing written, a failed commit leaving nothing written, and the edge cases the rules above imply.
