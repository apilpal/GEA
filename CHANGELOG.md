# Changelog

Short history of what changed. Older entries were removed because they described the earlier transport app; they stay in git history.

## Unreleased

### Added
- TRN-1 (#114), backend: read-only route summary (`GET /api/routes/summary`) and route detail with riders (`GET /api/routes/{id}`) for the admin and the office clerk. Everything is read from the database: driver, active riders, monthly fee and the expected monthly total (riders x fee). Riders show only id, name, admission number and class.
- TRN-1 (#114), page: the Transport page has a Routes section above the driver tools. Route cards (driver, riders, fee, expected per month, with totals) and a rider list per route, all from those two calls, no sample data. Checked in a browser at 360px width.
- Phase 5 (#40): `pnpm backup:status` also checks that the latest backup can be read and shows its row counts, with regression tests. The staff and recovery guides are still to be written after the pilot.
- Phase 0: data rules and roles, migrations and recovery plan.
- Phase 1: school data model (years, classes, subjects, attendance, exams, marks, invoices, payments), demo data (`pnpm seed-school`, 521 fake students), backup and restore (`pnpm backup`, `pnpm restore`).
- Phase 2: attendance entry, marks entry (with AB for absent), fee payments with receipts and admin-only reversals, student scorecards.
- Phase 3 (#35): Analytics page. School summary, grade and class comparison, follow-up labels (distinction, steady, borderline, at risk) and a student list per class, all computed on the server. Label limits are assumed until the school decides its pass mark.
- Phase 3 (#36): subject comparison (school average per subject, class-by-subject table, biggest bottlenecks) and notes that explain follow-up with a plain reason: low attendance, subject gap, weak subject, high spread, attendance gap. Limits are assumed until the school decides.
- Phase 3 (#37): Fee collection page for the admin and the office clerk. Due, collected, outstanding and overdue by fee type, class, transport route and month, payments by method, and follow-up lists of students with overdue or pending fees. Reversed payments are not counted as collected.
- Phase 4 (#38): mobile and accessibility polish. ₹ with Indian grouping everywhere (Reports, Dashboard demo data, students table) through one helper; page headings and notes readable on the dark theme; scorecard and fee statement readable on the dark theme; sticky first column on wide tables; 44px touch targets; stronger focus ring; table captions and column scopes; focus moves to the opened class; reduced-motion respected.
- Phase 4 (#39): print and CSV. Print buttons with a clean A4 layout (no menus, black on white, institution name and date on top) for scorecards, the school summary, class comparison and fee collection. CSV downloads for students, marks (AB written as AB, never zero), attendance and fees (paid and balance per invoice), checked by role. Text that could run as a spreadsheet formula is made harmless.
- Phase 5 (#40): operations. The app makes a daily backup by itself (after 2 o'clock, or as soon as it starts if the phone was off), `pnpm backup:drill` practises a restore on a temporary copy, `pnpm backup:status` shows backup age and problems, and `logs/ops.log` records refused access, failed bulk saves (attendance, marks, payments), server errors and backup results. No names, marks or amounts are ever written to it. Admins can read `GET /api/ops/status`.
- `pnpm dev` runs backend and frontend together; `scripts/termux-setup.sh` sets up Termux.
- `CLAUDE.md` and `CONTRIBUTING.md` for contributors.

### Changed
- SEC-7 (#163): guest access and the public dashboard routes are removed.
- CI (#196): only the production-safety workflow (`sec-6-production-safety.yml`) is kept. The manual issue-making, issue-checking and PR-link workflows were removed after they had done their job.
- SEC-6: in production the server refuses to start if login bypass is on or if `CORS_ORIGINS` is not a list of explicit public HTTPS origins (no wildcard, `null`, `http`, localhost or private addresses). Unknown origins get no CORS answer. A CI workflow and `docs/PRODUCTION-DEPLOYMENT.md` describe the rules. A school running on a LAN address or plain `http` must stay in development mode.
- SEC-5: strict content security policy. Inline `onclick` handlers, inline `style` attributes and inline `<style>` blocks were moved into TypeScript listeners and CSS files (`frontend/styles/components/`), so the policy has no `unsafe-inline`.
- SEC-1: server text is escaped before it goes into HTML (one shared `escapeHtml` in `frontend/src/ts/utils/escape.ts`), including toasts, chat, charts and the old driver and student tables.
- Removed the AI Chat feature (#152): its page, components, service and styles.
- SEC-4: the login token is no longer kept in localStorage or sessionStorage, where any script on the page could read it. The session lives in the HttpOnly cookie that the server sets at login; every request sends it automatically, and the app keeps only the signed-in user's name and role in localStorage. A token left behind by an older version is removed at start-up. Old frontend tests that expect the token in localStorage no longer describe the app. Note: with cookie sessions, forged requests from other sites are limited by SameSite=Lax only; a CSRF check belongs to SEC-8 (login hardening).
- SEC-3 (#83): teachers can no longer see or change fee data. Reports, Charts and Dashboard (they show revenue) are for the admin and the Office Clerk only, through one shared `require_finance`. The `fees` field is removed from student answers for teachers, and a teacher who sends a fee when adding or editing a student is refused. The transport table shows a dash instead of ₹0 when fees are hidden. Teachers opening Reports or the Dashboard get no revenue numbers until the dashboard is redesigned for each role (DSH epic).
- SEC-2 (#82): the student list, search, detail and edit endpoints are limited by role in the backend. Admin and Office Clerk see every student; a teacher sees only students in classes of the current session where they are the class teacher or teach a subject (counted once); a teacher with no active teacher profile sees nobody. Drivers, students and parents are refused for now, until drivers can be linked to routes (TRN-2).
- Removed the old `docs/` folder, unused tools (MCP server, VS Code extension, old end-to-end and root tests, build scripts) and stale reports. New documentation will be written after Phase 5.
