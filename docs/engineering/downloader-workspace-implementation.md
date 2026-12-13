# Downloader workspace implementation — My Courses unified learning dashboard

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/coursera-dl-gui-downloader` · Date: 2026-12-13

Implementation of the coursera-dl-gui-inspired downloader workspace plus the "Start Learning /
Continue Learning" update. Idea-level reuse of the GPLv3 upstream GUI only; no upstream source
was copied. The existing Python downloader, FastAPI backend and React frontend are reused
throughout; no Rust/Tauri.

## 1. What was built

### Backend (new)

- `offline_platform/backend/app/services/coursera_api.py`
  - `parse_cookie_text` — Netscape cookie file and Cookie-header parsing (`#HttpOnly_` handled).
  - `save_cookie_text` — validates that pasted cookies contain `CAUTH`, writes the configured
    cookies file atomically (`.tmp` + replace). Contents are never logged or returned.
  - `check_session` — validates the session against `GET /api/adminUserPermissions.v1?q=my`.
  - `fetch_enrolled` — `memberships.v1?q=byUser` then batched `courses.v1?ids=…` (20 per batch)
    with partner names/logos; 120 s in-memory TTL cache.
  - `inspect_slug` — resolves a slug to a course (`courses.v1?q=slug`) or a specialization
    (`onDemandSpecializations.v1?q=slug`) with child-course list.
  - 30 s HTTP timeout on all requests; auth failures raise `CourseraAuthError`.
- `offline_platform/backend/app/api/routes_coursera.py`
  - `GET /api/coursera/session` — account status (path presence, authenticated flag, error).
  - `POST /api/coursera/cookies` — import pasted cookies, verify the session.
  - `GET /api/coursera/enrolled?q=` — enrolled courses with `in_library` flags from the
    `Course` table; returns 200 with `authenticated: false` + error when the session is bad.
  - `POST /api/coursera/inspect` — slug inspection for the Course Slug DL page.
- `schemas.py` additions: `CourseraSessionOut`, `CourseraCookiesIn`, `CourseraCourseOut`,
  `CourseraEnrolledOut`, `CourseraInspectIn`, `CourseraInspectOut`.
- No database schema changes. No new progress store.

### Frontend (new/changed)

- `src/pages/MyCoursesPage.tsx` — unified dashboard (app entry route). Merges enrolled courses,
  library courses and download jobs by slug. Card states and actions:
  - A not downloaded → **Download** (creates a job via existing `POST /api/downloads`).
  - B downloading → blue progress bar driven by the real job progress + live status message,
    Cancel.
  - transfer complete but not yet imported → **Preparing course…** (never conflated with
    learning progress).
  - C downloaded, never studied → green **Downloaded** badge, Learning Progress 0%, **Start
    Learning** → `/courses/:id/learn` (first available lesson).
  - D in progress → Learning Progress XX% (green bar), **Continue Learning** →
    `/courses/:id/learn` (resumes last active lesson; when it is completed, the next incomplete
    lesson is preferred).
  - E completed → 100%, **Review Course** → `/courses/:id`.
  - Download failed → error + **Retry download** (existing retry endpoint).
  - "In your library, not in current enrollment" section keeps pre-existing local courses fully
    accessible without Coursera authentication.
- `src/pages/SlugDownloadPage.tsx` — slug/URL entry, inspection, specialization child-course
  selection, download selected courses or the whole specialization (`--spec` path preserved by
  the existing URL parser).
- `src/lib/courseStates.ts` — pure state derivation (`buildCourseCards`), unit-tested.
- `src/components/ThemeToggle.tsx` + `tailwind.config.js` `darkMode: 'class'` + dark variants in
  `styles.css`/`AppShell` — dark (default) and light themes, persisted in `localStorage`.
- `src/pages/SettingsPage.tsx` — "Coursera account" card: live session status, cookie import
  textarea, verification result. Cookie contents are never displayed after import.
- `src/components/AppShell.tsx` — nav: Library · My Courses · Course Slug DL · Active Downloads ·
  Settings, plus theme toggle.
- `src/pages/LearnPage.tsx` — resume fallback now prefers the next incomplete lesson when the
  last active lesson is already completed (requirement §6); otherwise unchanged.
- `src/api.ts` — Coursera session/enrolled/inspect types and fetchers.

### Reused existing capabilities (not rebuilt)

- Download execution, progress, cancel/retry, import pipeline: `services/downloads.py`,
  `POST /api/downloads`, `/api/downloads/{id}/cancel|retry` (job `importing` status maps to
  "Preparing course…").
- Course-level learning progress: `CourseSummary.progress_percent` / `completed_count` /
  `last_lesson_id` computed by the existing library/progress services.
- Playback resume: `players.tsx` already restores `position_seconds` for video and audio.
- Lesson player, course/learn pages, React Query/router conventions.

## 2. Verification evidence

Environment: Windows, backend interpreter
`C:/Users/tonyfreemind.SERVER2025/.conda/envs/00-Ian-AI/python.exe` (FastAPI present), Node 24.

| Check | Command | Result |
|---|---|---|
| Backend unit tests | `python -m unittest discover -s tests` (backend dir) | **83 tests, OK** (includes 16 new `tests/test_coursera_api.py`) |
| Frontend unit tests | `npm test` (vitest run) | **22 tests passed** (5 files; includes 10 new `src/lib/courseStates.test.ts`) |
| Frontend build / type-check | `npm run build` (`tsc --noEmit && vite build`) | **built in 3.55 s**, no TS errors |
| Live UI | `uvicorn app.main:app` on 127.0.0.1:8901 with seeded demo DB, IDE browser | screenshots captured, see below |

Live checks performed against the running app:

1. **My Courses dashboard** — dark theme default; unauthenticated banner shown when cookies are
   missing; local library courses rendered with Learning Progress 0% / 40% / 100%, badges
   Downloaded/Downloaded/Completed and Start Learning / Continue Learning / Review Course.
2. **Continue Learning** — navigating to `/courses/2/learn` opened the existing LearnPage on the
   last active lesson (Lesson 5), using the existing lesson player shell.
3. **Theme toggle** — switched dark → light and back; choice persists via `localStorage`.
4. **Cookie import (live)** — `POST /api/coursera/cookies` wrote the file to the configured
   path, the session check actually reached coursera.org, and the fake token was correctly
   reported as invalid/expired with `authenticated: false`. The cookie value never appeared in
   any response.
5. **Course Slug DL page** — renders; inspect/download flow exercised by unit tests with mocked
   Coursera responses (network-verified only for session check).

Screenshots were captured in the IDE browser during the session (dark dashboard with all three
learned states, light theme lesson page, settings account card, slug DL page).

## 3. Test coverage mapping (requirement §13)

| Scenario | Coverage |
|---|---|
| T1 new course → Download button, no progress conflation | `courseStates.test.ts` state A |
| T2 download complete → Downloaded badge, Start Learning, 0% | state C test + `importing`→preparing test |
| T3 Start Learning → correct course/lesson | live UI check (LearnPage fallback) |
| T4 partial completion → 40%, Continue Learning | state D test (4/10 → 40) |
| T5 resume with saved position | existing `players.tsx` resume (pre-existing tests) + LearnPage |
| T6 completion → 100%, Review Course | state E test |
| T7 restart persistence | progress stored in SQLite via existing progress API (schema unchanged) |
| T8 offline operation | enrolled failure path returns local courses; `localOnly` tests |
| T9 pre-existing courses recognized | `localOnly` section + importer unchanged |
| T10 incomplete download → not enabled prematurely | `preparing`/`failed` state tests |

## 4. Known limitations

- The enrolled-course list requires a valid Coursera session; without cookies the dashboard
  still shows local courses and slug downloads still work.
- Coursera resolution/concurrency/delay knobs from upstream Settings are intentionally not
  added; the existing CLI does not expose them and downloader internals must not be altered.
- Reading-position restore reopens the correct reading lesson (existing behavior); there is no
  scroll-offset persistence in the existing player to reuse.
- `EnrolledCourse.progress` upstream is hard-coded `None`; our dashboard instead uses local
  learning progress, so Coursera-side completion is not shown.
- Playwright E2E for the new page was not added; the existing `platform.spec.ts` suite requires
  the full app plus a real archive fixture. Unit tests + live verification cover the states.
