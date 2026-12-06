# School Management Application

A mobile-first school operations Progressive Web App built with a FastAPI backend and a TypeScript frontend. It runs on a phone in Termux with SQLite, no Docker needed.

**Status:** under active development, phase by phase (see [Roadmap](ROADMAP.md)). Done so far: school data model and demo data, backup and restore with a daily automatic backup, attendance entry, marks entry, fee payments and receipts, student scorecards, analytics, fee collection, mobile polish, and print and CSV exports. Next: security and privacy fixes and a screen-by-screen redesign (see [the plan](UI-PRIVACY-SECURITY-PLAN.md)), and preparation for a staff pilot.

This repository is public and contains **fake demo data only**.

## Quick start

Works on Termux (Android) and on any Linux shell. You need `git` installed.

```bash
git clone https://github.com/apilpal/GEA.git
cd GEA
bash scripts/termux-setup.sh   # first time only: installs everything, asks for an admin login
pnpm dev                       # every time: starts backend and frontend together
```

Open **http://127.0.0.1:5173** and sign in with the admin account you created.
The API documentation is at **http://127.0.0.1:8000/docs**.

The first setup can take 10-30 minutes on a phone because two Python packages are compiled.
`RELOAD=1 pnpm dev` restarts the backend when you change Python code.

## Project layout

```
backend/        FastAPI app (src/api/v1/routers, src/services, src/core), Alembic migrations, SQLite data
frontend/       TypeScript + Vite PWA (src/ts, src/scss)
scripts/        termux-setup.sh (one-time setup) and dev.mjs (runs both servers)
```

## Useful commands

| Command | What it does |
| --- | --- |
| `pnpm dev` | Start backend (port 8000) and frontend (port 5173) |
| `RELOAD=1 pnpm dev` | Same, and restart the backend when you change Python code |
| `pnpm create-admin` | Run the database/admin setup again (existing users are kept) |
| `pnpm seed` | Add or refresh the 75 sample students and 5 sample drivers (fee 500 each). Your own records and logins are kept, and it is safe to run again |
| `pnpm seed-school` | Load the fake demo school (521 students). Do not run `pnpm seed` after it |
| `pnpm backup` / `pnpm restore` | Back up or restore the SQLite database |
| `pnpm backup:drill` | Practise a restore on a temporary copy of the newest backup (live data is not touched) |
| `pnpm backup:status` | How old the newest backup is and what went wrong in the last 24 hours |
| `pnpm relink` | Dry run: link older students, drivers and routes to real route and class rows (add `--apply` to write; run `pnpm backup` first) |

The maintained
backend tests are in `backend/tests_school/` (see `CLAUDE.md` for the command).

## Documentation

- [Contributor and technical guidance](CLAUDE.md)
- [Roadmap](ROADMAP.md) - what is done, what is in progress and what comes next
- [UI, privacy and security issue plan](UI-PRIVACY-SECURITY-PLAN.md) - includes a progress note: security issues SEC-1 to SEC-6 are done
- [Production deployment settings](docs/PRODUCTION-DEPLOYMENT.md)
- [SEC-2 design: student data by role](docs/security/SEC-2-role-scoped-student-data-design.md)
- [Changelog](CHANGELOG.md)

Public documentation and examples are school-neutral. Institution identity is not yet a configurable application feature: the Settings field is a placeholder and the print/export header still uses a hard-coded value.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow. In short:

1. Fork the repository (or create a branch if you have push access).
2. Make your change on a branch: `git checkout -b my-change`.
3. Run the tests that apply to your change.
4. Open a pull request describing what you changed and why.

One automatic check exists: the production-safety workflow (`.github/workflows/sec-6-production-safety.yml`). It runs on pull requests that touch the frontend or the server settings, and on every push to `main`. It does not run the full test suites, so please run the tests yourself before opening a pull request. Linking a pull request to its issue is done by hand: write `Closes #N` in the description.

## License

ISC (see `frontend/package.json`).
