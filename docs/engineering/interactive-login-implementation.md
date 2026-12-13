# Interactive login, specialization hierarchy and UI update — implementation report

Repository: `FreemindTrader/dl_coursera` (offline platform lives in `offline_platform/`) ·
Branch: `feature/coursera-dl-gui-downloader` · Date: 2026-12-13

Implements the "Complete Coursera Offline Platform UI, Interactive Login, Persistent
Authentication, and Specialization Hierarchy" task in milestones. Idea-level reuse of the
upstream Rust GUI only (no GPLv3 source copied). The Python downloader is unchanged; the
platform owns authentication and hands the downloader its existing `--cookies` file.

## 1. Rust GUI login — verified facts (Phase 1)

Source: `external/coursera-dl-gui/src-tauri/src/lib.rs:53-210`, `auth.rs` (desktop automation
was not available; source used as the authoritative reference as instructed). Full findings in
`docs/engineering/rust-gui-login-analysis.md`. Summary:

- Embedded incognito webview at `https://www.coursera.org/?authMode=login` (980×720).
- Polls the native cookie store every 600 ms (up to ~5-6 min) for `CAUTH` on
  `coursera.org`/`.coursera.org` domains (HttpOnly — invisible to `document.cookie`).
- Closes the window on capture, saves the cookie header to a file in app data, validates via
  `adminUserPermissions.v1?q=my`, returns a profile. Cancel + timeout paths exist.
- `check_auth` on startup re-validates stored cookies (existence ≠ authenticated).
- Logout deletes stored cookies locally (no remote revocation).

## 2. Milestone 1 — Interactive authentication

### Backend

- `offline_platform/backend/app/services/auth_manager.py` (new):
  - `start_login` spawns a daemon thread that launches a **Playwright headful Chromium
    persistent context** (profile at `backend/data/auth/browser-profile/`, git-ignored) at the
    same Coursera login URL; polls `context.cookies()` every 1 s (timeout 6 min) for `CAUTH` on
    Coursera domains — the same detection principle as upstream, without reading arbitrary
    browser profile databases.
  - On capture: browser closes, cookies are written in **Netscape format** to the configured
    `cookies_path` (atomic write; exactly the file dl_coursera already consumes), the session is
    validated against `adminUserPermissions.v1`, and metadata (`data/auth/session.json`:
    user id, validated-at, expiry, cookie path, method) is stored. **No cookie value is ever
    logged, echoed or exposed by any API.**
  - `stored_session_status` combines file presence, cached validation (5 min TTL, keyed by
    cookie path) and live login progress. File existence is never treated as authentication.
  - `cancel_login`, `delete_session` (logout: cookie file + metadata + browser profile),
    `validate_for_download` (fast-fail for the downloader).
- `offline_platform/backend/app/api/routes_auth.py` (new):
  `POST /api/auth/login`, `POST /api/auth/cancel`, `POST /api/auth/logout`,
  `GET /api/auth/status?validate=0|1`, `GET /api/auth/validate`. Second concurrent login → 409.
- Fixed a deadlock found during testing (`cancel_login` called `login_status` inside its own
  `threading.Lock`); the status cache is now keyed by cookie path.

### Frontend

- `src/pages/LoginPage.tsx` (new): branding, connection status, **Login to Coursera /
  Reconnect** button, live phase feedback (opening → waiting-for-sign-in → verifying →
  success), Cancel, error + Retry, timeout messaging, offline fallback link. Redirects to
  My Courses once validated.
- `src/components/AppShell.tsx` (rewritten): left sidebar (logo, My Courses, Course Slug DL,
  Active Downloads, Settings, Library), bottom **account area** with connection status,
  Login/Reconnect/Logout, theme toggle; mobile top-bar fallback. Entry points for login: initial
  screen banner, sidebar account area, Settings, login page, expired banner.
- `src/pages/SettingsPage.tsx`: Coursera account card now shows status, last validation time,
  Login/Reconnect/Logout/Validate-now; the manual cookie paste was demoted to a collapsed
  "Advanced" fallback (interactive login is the primary path).
- `src/pages/MyCoursesPage.tsx`: expired/not-connected banner with Reconnect button.

### Migration (legacy cookie)

- Nothing depends on the owner's personal cookie: the configured `cookies_path` remains a
  setting, but the interactive login is what populates it. Existing files keep working until
  they expire; the status endpoint reports expired sessions and offers Reconnect. Downloads and
  progress are untouched by logout.

## 3. Milestone 2 — Downloader integration

- `services/downloads.py::run_job` now validates the stored session **before** starting the CLI
  (only when a cookies path is configured). Invalid/missing session → job fails immediately with
  "Coursera authentication failed" and the actionable error, instead of a scraper error.
- `dl_coursera` CLI is unchanged — it still receives `--cookies <file>`; the platform supplies
  the file it wrote after interactive login. CLI users are unaffected.

## 4. Milestone 3 — UI reconstruction

- Dark theme default with persisted toggle (`ThemeToggle`), Rust-GUI-style left sidebar,
  account area, blue action buttons, provider labels on cards, separate blue download progress
  and green learning progress, consistent spacing/cards (shared `DashboardCard`).

## 5. Milestone 4 — Learning hierarchy

- Backend: `GET /api/library/programs` groups courses by the importer's `collection_slug`
  metadata (real archive data — no title-similarity inference): title, artwork, course count,
  aggregated lesson/completion counts, overall progress, member course summaries.
- Frontend: My Courses shows **Specializations & Certificates** program cards (Level 1);
  `src/pages/ProgramPage.tsx` (Level 2, route `/programs/:collectionSlug`) shows the program
  overview, breadcrumbs, overall progress, **Download All** (only missing courses) and member
  course cards with per-course download/learning state. Course → module → lesson navigation is
  the existing untouched UI. Existing downloads and progress are preserved (data-driven from the
  same rows).

## 6. Verification evidence

Environment: backend interpreter `.conda/envs/00-Ian-AI/python.exe`, Playwright 1.66 with
chromium-1259 installed, Node 24.

| Check | Command | Result |
|---|---|---|
| Backend tests | `python -m unittest discover -s tests` | **96 tests OK** (13 new in `tests/test_auth.py`: Netscape writing loadable by `MozillaCookieJar`, metadata secrecy, status/expiry/caching, logout deletion, login start/conflict/cancel routes, programs grouping) |
| Frontend tests | `npm test` | **22 passed** |
| Build | `npm run build` | clean (`tsc --noEmit` + vite) |
| Live endpoints | curl against running server | health OK (44 courses/2227 lessons intact); `/api/auth/status` reports expired stored session with `authenticated:false`; `/api/library/programs` groups IBM AI Enterprise Workflow (6 courses/304 lessons), IBM RAG and Agentic AI (10), Google Data Analytics (9) from real metadata |
| Login flow | `POST /api/auth/login` then `POST /api/auth/cancel` | phase `opening` → `waiting` (Chromium window opened and loaded Coursera) → `cancelled`, browser closed, status returns to expired-session report with no retry loop |
| UI screenshots | IDE browser | login page (status + Reconnect + offline link), My Courses (expired banner, Specializations & Certificates program cards with real artwork), program details (breadcrumb, overview, 0/304 lessons, member course cards with Downloaded badge, learning progress, Start Learning) |

Actual Coursera sign-in (credentials/MFA) is performed by the account owner through the opened
browser window; automated tests mock the browser and Coursera API. Tests D (expired session →
reconnect prompt) and F-part (logout removes files) are covered by unit tests; the remaining
end-to-end login/reboot scenarios require the user's real sign-in.

## 7. Security checks

- Cookie values appear in no API response, log line, or test assertion (asserted in tests).
- Auth material lives only under git-ignored `offline_platform/backend/data/`
  (`.gitignore` line verified with `git check-ignore`).
- Logout deletes cookie file, metadata and browser profile; downloads/progress untouched.
- No browser-profile database reading; login is always explicitly user-initiated.

## 8. Known limitations

- Secure-at-rest protection is the OS account + git-ignored data directory (the "backend
  service" option from the task); DPAPI encryption is not applied yet.
- Logout is a local disconnect (matches upstream); remote Coursera session revocation is not
  attempted.
- One browser profile is kept; "account switching" = Logout (wipes profile) → Login as the
  other account. Sessions are never mixed because each login replaces the single stored session.
- Program "Download All" only creates jobs for member courses not yet in the library.
- The Rust GUI's per-file download progress UI and pacing controls remain out of scope (CLI
  does not expose them).
