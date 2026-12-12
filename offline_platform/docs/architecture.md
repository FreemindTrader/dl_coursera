# Architecture

## Shape of the system

```
offline_platform/
  backend/
    app/
      main.py            FastAPI app, SPA fallback, startup import
      config.py          paths and defaults
      database.py        SQLAlchemy engine and session factory
      models.py          Course / Module / Lesson / Resource / progress / jobs / settings
      schemas.py         Pydantic response models
      security.py        path containment helpers
      api/               health, library, media, progress, settings, downloads
      services/          importer, library queries, reading sanitizer, subtitles,
                         download runner, settings store
    data/                platform.db, manifests, download logs (created at runtime)
    tests/               unittest suite, uses a temporary data directory
  frontend/
    src/pages/           LibraryPage, CoursePage, LearnPage, DownloadsPage, SettingsPage
    src/components/      player, lesson list, UI primitives
    src/api.ts           typed fetch client
    e2e/                 Playwright specs
    dist/                production build served by the backend
  Start-OfflineCoursera.ps1
```

The backend is the only process that touches the filesystem. The browser talks to it over
`http://127.0.0.1:<port>/api/...`; in development Vite proxies `/api` to port 8000.

## Request flow

1. `POST /api/library/rescan` (or startup auto-import) scans the library root.
2. The importer reads each course's crawl metadata, matches outline items to numbered
   directories, classifies each lesson, records every file as a `Resource`, and writes a
   versioned manifest to `data/manifests/<course_id>.json`.
3. Library and course endpoints read rows from SQLite, not from the archive, so browsing is
   instant and the archive stays read-only.
4. Media endpoints stream files with byte-range support and sanitize HTML before it reaches
   the browser.

## Data model

| Table | Purpose |
|---|---|
| `courses` | One row per course; `collection_slug` / `collection_title` group certificate children; `kind` distinguishes `course` from `certificate` |
| `modules` | Ordered sections of a course |
| `lessons` | Ordered items; `lesson_type` is `video`, `audio`, `reading`, `quiz`, `attachment` or `unavailable`; `stable_key` preserves identity across rescans |
| `resources` | Files attached to a lesson: video, audio, subtitle (with language), reading HTML, attachments |
| `lesson_progress` | `completed` flag and last `position_seconds` |
| `course_state` | Last lesson opened, used for "Continue learning" |
| `download_jobs` | CLI runs: status, progress, message, error, log path |
| `settings` | User overrides for library/media/cookies paths and downloader options |

Because the importer upserts lessons by `stable_key`, a rescan keeps progress instead of
recreating lessons with new identities.

## Lesson classification

`_build_resources` inspects the files inside a lesson directory:

- a video file makes the lesson `video`;
- otherwise narration audio with a reading page makes it `reading` (the page is primary);
- audio without a page makes it `audio`;
- a page alone makes it `reading`;
- subtitles become `subtitle` resources with a language code derived from the filename;
- other files become `attachment`.

Each lesson also stores `available`, so locked or missing items are visible as
`Not downloaded` rather than silently disappearing.

## Media pipeline

- **Video/audio** — `GET /api/library/resources/{id}/file` streams the file. Range requests
  return `206` with `Content-Range`, which is what seeking needs.
- **Subtitles** — `GET /api/library/lessons/{id}/subtitles` converts SRT to WebVTT on demand
  and serves it as `text/vtt`. The player attaches it as a `<track>`.
- **Readings** — the importer stores the page; the media route returns sanitized HTML with a
  strict CSP (`default-src 'none'`, no scripts, no frames). The frontend renders it in a
  `sandbox=""` iframe, so a malicious page cannot reach the app.
- **Transcript** — `GET /api/library/lessons/{id}/transcript` extracts readable text for
  search and for the reading sidebar.

## Security boundaries

| Boundary | Behaviour |
|---|---|
| Path containment | Every file read goes through `security.resolve_within`; `..` and absolute escapes are rejected |
| Artwork | Served only when the resolved path is inside the library or media root, otherwise `403` |
| Readings | Sanitized server-side, served with CSP, framed with `sandbox=""` |
| Cookies | The settings page exposes only the path and existence; the file is never read into a response or a log |
| Downloads | URL is validated; the destination must be inside the library root |
| Network | Server binds `127.0.0.1`; the offline E2E test blocks every non-local request and asserts none occurred |
| Archive | Import and playback are read-only; only `backend/data` is written |

## Progress and resume

The player sends `PUT /api/progress/lessons/{id}` with the current position (throttled) and a
`completed` flag when the media ends. Readings do not auto-complete: they are marked complete
manually with the **Mark as complete** button. The course state records the last lesson, and
the library card links straight back to it.

## Download manager

`POST /api/downloads` validates the Coursera URL, resolves the destination, records a
`DownloadJob`, and starts a background thread that runs:

```
<python> dl_coursera_run.py <url> --output-directory <destination> ...
```

stdout is captured line by line into `data/logs`, progress is parsed from the CLI output, and
the job becomes `importing` when the process exits `0`. The library rescan then runs
automatically, so new courses appear without a restart. Cancel sends a terminate signal;
retry creates a fresh job from the stored options.

`GET /api/downloads/events` is a server-sent event stream used by the downloads page.

## Frontend

React 19 + TypeScript + Vite + Tailwind, with TanStack Query for data fetching. Routes:

| Route | Page |
|---|---|
| `/` , `/library` | Library with collection groups, search and progress |
| `/courses/:courseId` | Course overview and module outline |
| `/courses/:courseId/learn/:lessonId` | Lesson player / reader with sidebar and prev/next |
| `/downloads` | Download form, job list, live log |
| `/settings` | Paths, downloader options, playback speed |

The production build is copied into `dist/`; the backend serves `index.html` for unknown
routes so deep links work.

## Testing architecture

| Layer | Tool | Location |
|---|---|---|
| Backend unit / API / import | `unittest` + FastAPI `TestClient` | `backend/tests` |
| Real archive import | `unittest` against `C:\Coursera\Archive` | `backend/tests/test_real_archive.py` |
| Frontend components | Vitest + Testing Library | `frontend/src/**/*.test.*` |
| Browser end-to-end | Playwright (`msedge`) | `frontend/e2e` |

Backend tests set their own temporary `OFFLINE_PLATFORM_DATA` and assert the resolved data
directory is temporary, so a test run can never rewrite the real library database.
