# frontend/CLAUDE.md

Frontend rules for Claude. Read the root `CLAUDE.md` first: the business rules, commands and how we work are there and apply here.

## Code map
- Frontend: each screen is a page manager in `frontend/src/ts/page-managers/*-manager.ts`. **A new page needs four edits**: the menu item and `<div id="x-page" class="page">` in `frontend/index.html`, the entry in `navigationConfig` in `src/ts/router.ts`, the title in `PAGE_TITLES` in `src/ts/demo-data.ts` (a page missing there silently falls back to the dashboard), and an export in `page-managers/index.ts`.
- `frontend/styles.css` is **compiled from SCSS and committed**. If you change `src/scss`, rebuild it. Styles for the newer pages now live in `styles.css`; styles for a web component live in `frontend/styles/components/<name>.css` and the component loads them with a `<link>` inside its shadow root (the Vite config copies that folder into the build).
- **Strict content security policy (SEC-5).** The API sends `script-src 'self'; style-src 'self'` and no `unsafe-inline`. So: no inline `onclick` or other `on...=` attributes (add the listener in TypeScript), no `style="..."` attributes in HTML text, and no `<style>` blocks or `createElement('style')`. Setting `element.style.x = ...` from code is allowed. Check a new page in the browser console for "Refused to ..." messages.
- Put server text on the page with `textContent`, never `innerHTML`. Where a template is unavoidable, pass every server value through `escapeHtml` from `src/ts/utils/escape.ts`.
- Never store a login token in localStorage or sessionStorage. The session is the HttpOnly cookie (`credentials: 'include'`); `auth-service.ts` keeps the token in memory only.
- Show money only with `formatRupees` from `src/ts/services/money.ts` (₹, Indian grouping). Never write `$` or format rupees by hand.
- `styles.css` has no global `box-sizing: border-box`. The newer page roots get it from the `mobile-polish` rules in `styles.css`; add your new page root to that list. Panels that are always light (scorecard, fee statement) need explicit dark text colors, because the theme's text color is light on the dark theme. Check a new page at 360px width on both themes.
- Print styles live in the `mobile-polish` section of `frontend/styles.css` (`.no-print`, `.print-only`; use `exportBar()` on a new report).

## Pitfalls we already hit
- `demo-data.ts` still shows built-in sample data while the database is empty.
