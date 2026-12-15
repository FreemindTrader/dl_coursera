# Task state

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/jellyfin-nfo-and-ibm-certificate`
· Base commit: `0457d23` · Updated: 2026-12-11

## Current objective

1. Generate Jellyfin NFO metadata for `dl_coursera` in two organisation modes: course =
   show/module = season/lesson = episode (automatic for the `jellyfin` profile), and
   Professional Certificate = show/course = season/lesson = episode. Metadata must be the
   real Coursera title/description/order/relationship/artwork, must work offline from the
   existing archive, and must degrade when a field is unavailable. Commit locally; no push.
2. Download the complete Coursera Professional Certificate `ibm-rag-and-agentic-ai` with
   `C:\Coursera\CourseraCookies.txt` into `C:\Coursera\Archive`, verify completeness and
   export it to Jellyfin, then verify the real files.

## Completion state

Task 1: `TEST VERIFIED` — committed locally as `ec5a6d6`, not pushed.
Task 2: `TEST VERIFIED` — the certificate was downloaded in full, audited per outline item,
exported as one Jellyfin show and verified with FFprobe and NFO parsing. Jellyfin server
scan/playback and VLC playback were not tested (no server, VLC not installed).

## Completed (Task 1)

- `dl_coursera/media_export/jellyfin.py`: `ShowInfo`/`SeasonInfo`/`EpisodeInfo`, builders
  for `tvshow`, `season` and `episodedetails`, atomic `<name>.part` writes, `unchanged`
  detection, `validate_nfo()` and `validate_library(require_media=...)`.
- `dl_coursera/media_export/artwork.py`: PNG/JPEG header sniffing (no Pillow), poster
  (square/portrait, min edge 400), fanart (landscape, width 800), square backdrop
  fallback, byte-stable copies, cached downloads, FFmpeg thumbnail extraction.
- `dl_coursera/certificate.py`: fetch public Professional Certificate metadata (ordered
  `courseIds`, titles, descriptions, tagline, partner, logo, `promoPhoto`), cache in
  `.cache/certificate.json` without cookies or signed URLs, `--fetch-certificate` entry.
- `organizer.py`: `build_certificate_plan()` (certificate = show, certificate `courseIds`
  order = season number), metadata-only execution, artwork placement, thumbnails from the
  archive source when exported media is absent, `build_plan(courses=...)` for spec-level
  metadata.
- `Crawler.py`/`define.py`: store course `description`, `partner`, `brandingImage`,
  `promoPhoto` and module `description`.
- CLI: `--generate-jellyfin-nfo`, `--jellyfin-organization`, `--jellyfin-metadata-only`,
  `--jellyfin-artwork {auto,off}`, `--fetch-certificate`; Jellyfin NFO is automatic for the
  `jellyfin` profile and metadata-only runs; certificate mode no longer passes an invalid
  `season_mode`.
- Tests: `test/test_jellyfin_nfo.py` (15) and two new CLI tests.
- Docs: README, DEVELOPMENT, ARCHITECTURE, DECISIONS, KNOWN-ISSUES, TESTING and
  `COURSERA_JELLYFIN_NFO_REPORT.md`.

## Completed (Task 2)

- Cookies verified against the authenticated API (HTTP 200 for every request); the public
  certificate payload was fetched once and cached at
  `C:\Coursera\Archive\ibm-rag-and-agentic-ai\.cache\certificate.json` with 10 courses in
  `courseIds` order.
- Full download with `--spec --download-reading-audio --verify-download`: exit 0 in
  `1 h 9 m 34 s`, 358 tasks, no failed download, archive 3.84 GiB = 110 MP4, 110 SRT,
  110 HTML, 86 MP3, 52 PNG.
- Jellyfin export (`--jellyfin-organization certificate --media-profile jellyfin`): exit 0
  in `2 m 18 s`; 110 episodes, 10 seasons, 121 NFO, 110 thumbnails, 0 conflicts.
- Real-file verification: `ok=True`, 0 errors, 1 informational warning; all 110 output
  MKVs are H.264 + AAC + SubRip; season numbers/titles/IDs match Coursera; per-season media
  counts equal the archive (16, 8, 8, 6, 9, 16, 15, 14, 15, 3); 10/10 season posters;
  no `.part` files.
- Report: `COURSERA_IBM_CERTIFICATE_REPORT.md`; machine evidence
  `../validation_ibm_jellyfin/verify.json`; logs `validation_ibm_certificate_download.log`,
  `validation_ibm_certificate_audit.log`, `validation_ibm_jellyfin_export.log`.

## Follow-up fixes after `ec5a6d6`

- `completeness.py`: split `cached_inventory()`/`cached_assets()` into reusable
  `inventory_from_payload()`/`assets_from_payload()`; `verify_course()` and
  `verify_and_report()` accept a pre-built `cached=` asset map.
- `dl_coursera_run.py`: `_spec_audit_targets()` maps the certificate-root spec cache to the
  numbered child course directories (ignoring `resource/`), and the spec audit passes the
  per-course inventory/assets. Before this, `--verify-only --spec` reported `items=0` for
  every course because child courses have no `.cache/crawl.json`.
- `artwork.py`: WebP (VP8X/VP8/VP8L) dimension parsing in `image_size()`; three course
  `promoPhoto` files are WebP and previously produced no season poster (reported as 0x0).
- `organizer.py`: `export_certificate_library()` now writes `profile` into the show
  `media-library.json`; the first export left it `null`.
- Tests: `SpecAuditTests` in `test/test_completeness.py`; WebP dimension,
  manifest-profile and missing-course-season-order tests in `test/test_jellyfin_nfo.py`
  (102 tests total).

## Verification evidence (latest run)

- `python -m unittest discover -s test -t .` → `Ran 102 tests in 18.184s`,
  `OK (skipped=2)`.
- `python -m compileall -q dl_coursera dl_coursera_run.py` → exit 0.
- `git diff --check` → exit 0.
- Offline spec audit (`--verify-only --spec`) → 418 items: 220 COMPLETE, 0 PARTIAL,
  0 MISSING, 42 UNSUPPORTED, 156 ACCESS-RESTRICTED; `inventory=cache`.
- Earlier Task 1 evidence: metadata-only export of
  `develop-generative-ai-applications-get-started` → 16 episodes in 3 seasons, 20 NFO,
  poster + fanart, 16 thumbnails, `validate_library(require_media=False)` `ok=True`,
  second run unchanged (`../validation_jellyfin_nfo/`).

## In progress / next executable steps

None required for the requested tasks. Optional, not authorized here:

1. Jellyfin server scan and playback of `C:\Coursera\Jellyfin\IBM RAG and Agentic AI`.
2. Re-run `--verify-only --spec` after any further exporter change (no re-download needed).

## Blocked decisions required from owner

- Push or pull request: not authorized.
- Jellyfin server scan/playback: no server available here; structural validation only.

---

## Offline learning platform (2026-12-12)

Branch: `feature/offline-learning-platform`, created from `master` `e3b49d8`.
Commits: `2cfddd3` (foundation), `93dea0e` (importer and library APIs), `140123d`
(learning interface, media, progress, downloads, E2E). Documentation, screenshots and
verification follow-ups are committed in the final local commit of this branch. Not pushed.

### Objective

A local-first web application over the downloaded archives: library import, course/module/
lesson browsing, video/audio playback with subtitles, reading renderer, progress and resume,
self-review quizzes, download manager wrapping the existing CLI, offline verification,
launcher and documentation. Real Coursera metadata only; no fabricated content.

### Completion state

`TEST VERIFIED` for the platform scope. `INTEGRATION VERIFIED` for the real archive import.
Push is not authorized.

### Evidence

- `python -m unittest discover -s tests -t .` → `Ran 61 tests`, `OK`.
  `test_real_archive.py` imports `C:\Coursera\Archive\ibm-rag-and-agentic-ai`: 10 courses in
  order, 220 lessons (110 video / 110 reading), real collection title, artwork, subtitles on
  every video.
- `POST /api/library/rescan` → `courses=29 modules=104 lessons=897 resources=1535`, 0 errors.
- `npm test` → 8 passed (Vitest + Testing Library).
- `npm run build` → `tsc --noEmit && vite build`, exit 0.
- `npx playwright test` → 9 passed, 2 skipped. The offline spec blocks every non-local
  request and asserts `blocked == []`.
- `Start-OfflineCoursera.ps1 -Port 8011 -NoBrowser` → `/api/health` returned
  `courses: 29`, `lessons: 897`.
- Media: range request `206` with `Content-Range: bytes 0-3/32`; SRT→WebVTT; reading CSP
  `default-src 'none'`; asset traversal rejected; artwork outside roots `403`.
- Screenshots captured from the running UI into `docs/screenshots/`.

### Fixes made during final verification

- `services/library.py` and `LibraryPage.tsx`: certificate groups sort before standalone
  courses; the client now keys the sort on `collection_title` because child courses keep
  `kind = course`.
- `LessonView.tsx`: a downloaded quiz rendered the self-review panel twice; now exactly one.
- `services/downloads.py`: the downloader's stdout pipe is closed in `finally`, removing a
  `ResourceWarning` and the handle leak.
- `ui.test.tsx`: the `ProgressBar` clamp test selected the outer track instead of the fill.
- `Start-OfflineCoursera.ps1` added, plus `backend/requirements.txt`.

### Platform documentation

`offline_platform/docs/` (setup, architecture, API, user guide, implementation status,
testing, known issues, screenshots) and the README section "Offline learning platform".

### Known non-goals / limits

- Quizzes are self-review only; answer keys are not fabricated.
- No Jellyfin/Plex/Emby server or headset test for the platform.
- No standalone audio-only lesson exists in the current archive, so that E2E case is skipped;
  the audio player is unit-tested.
- Server binds loopback only and has no authentication.
- Push, publish and deploy remain unauthorized.

---

## IBM AI Enterprise Workflow download and offline parity (2026-12-12)

### Objective

Download
`https://www.coursera.org/organizations/eli-lilly/specializations/ibm-ai-workflow?authProvider=eli-lilly`
with the existing downloader, import it, and prove that the offline UI keeps the Coursera
outline (modules, lesson groups, item order, withheld items) and plays/renders the new
content. Fix every bug found in that path. Archive stays read-only; metadata is real Coursera
data.

### Download evidence

Command (exit non-zero, 45 m 30 s, 444/444 tasks, 0 logged errors):

```powershell
python dl_coursera_run.py ibm-ai-workflow --spec --outdir "C:/Coursera/Archive" `
  --cookies "C:/Coursera/CourseraCookies.txt" --quiz --download-reading-audio --verify-download
```

The non-zero exit came from four false PARTIAL audit results, not from failed downloads:
three "missing local asset references" caused by cross-page anchors, and one lecture
(`Evaluation Metrics`) whose video was attributed to the reading supplement with the same
slug. One UNSUPPORTED (`Case Study Answer Key Notebook`, ungraded lab) and 57
ACCESS-RESTRICTED locked items are expected.

### Fixes

- `dl_coursera/completeness.py`:
  - `_content_stats()` scans only real asset attributes (`img`, `video`, `audio`, `source`,
    `track`, `link`, `script`, `iframe`, `object`, `embed`, `input`) instead of every
    `href`/`src`, so `references.html#smote`-style page links no longer count as assets.
  - `_find_item_dir()` accepts a `claimed` set and `verify_course()` consumes one directory per
    outline item, so repeated slugs in a lesson (`evaluation-metrics` reading + lecture) map to
    their own directories.
- `offline_platform/backend/app/services/importer.py`:
  - specialization children keep `skippedItems` and `description` from the spec crawl;
  - `_outline_slots()` places modules and lessons by Coursera `module_index`/`lesson_index`,
    keyed by `module_id`/`lesson_id`, and inserts withheld-only modules/lessons
    (capstone modules 2–4, MCP lesson 3);
  - `_module_lessons()` merges withheld items at their online `position` and labels them
    `unavailable`;
  - `import_course_data()` deletes outline rows that Coursera no longer lists, including stale
    modules, so a rescan no longer leaves duplicated rows behind.
- `dl_coursera_run.py` audit path unchanged; the archive and its original reports were not
  rewritten.
- UI: `LessonView` hides completion for unavailable items and `UnavailableMedia` says
  "No offline copy is available for this item."; quiz pages render once with the self-review
  callout; `LessonView.test` gained a withheld case; `src/test/setup.ts` cleans the DOM
  between tests.

### Verification (executed in this task)

- `python -m unittest discover -s offline_platform/backend/tests -t offline_platform/backend`
  → `Ran 66 tests`, `OK`.
- `python -m unittest discover -s test -t .` (downloader) → `Ran 104 tests`,
  `OK (skipped=2)`.
- `npm test` → 4 files, 12 tests passed; `npm run build` → exit 0
  (`index-BDEHv3fa.js`).
- `npx playwright test` with `OFFLINE_PLATFORM_PYTHON` set → `11 passed, 2 skipped`
  (two new specialization tests: grouped outline + withheld item).
- Import: `courses=35 modules=122 lessons=1399 resources=2063`, 0 errors.
- Outline parity: 304/304 entries for the six new courses, exact module/lesson/item order and
  availability; 7 titles differ only by collapsed whitespace. Same check on
  `ibm-rag-and-agentic-ai`: 418/418 entries.
- Re-audit of the new archive (cached spec inventory): every course `complete: True`,
  `PARTIAL=0`, `MISSING=0`; 246 COMPLETE, 57 ACCESS-RESTRICTED, 1 UNSUPPORTED.
- UI evidence: `docs/screenshots/ibm-ai-workflow-{course,outline,video,reading,quiz,withheld}.png`.

### State

`INTEGRATION VERIFIED` for download import and outline parity; `TEST VERIFIED` for the
platform build, unit and E2E suites. Local commit only. Push, publish and re-download remain
unauthorized.

### Limits

- Titles with double or non-breaking spaces are normalised by the importer; a handful of
  labels differ from Coursera by whitespace only.
- The specialization has no Jellyfin artwork, so course cards use the monogram placeholder.
- 57 items are locked for this account on Coursera; offline they are listed and labelled, not
  fabricated.

## 2026-12-13 — Docker deployment to the NAS (new task)

- Goal: run the platform as one Docker container on the Synology NAS at
  `dgnas.pcguard.com` (`10.86.12.88`), with the course archive bind-mounted into the
  container.
- Probed: SSH 22 / SMB 445 / DSM 5000,5001 open; no Docker API exposed; SSH requires a
  password (no key auth). Workstation has no local Docker.
- App is already env-driven (`COURSERA_LIBRARY_ROOT`, `OFFLINE_PLATFORM_DATA`,
  `COURSERA_MEDIA_ROOT`, `COURSERA_COOKIES_PATH`, `DL_COURSERA_PYTHON`,
  `OFFLINE_PLATFORM_NO_AUTO_IMPORT`), `/api/health` exists — good fit for a single image.
- Added (IMPLEMENTING, not yet built/run): `offline_platform/docker/Dockerfile`
  (node:20 frontend build → python:3.12-slim runtime, serves
  `frontend/dist`, installs dl_coursera from repo root),
  `offline_platform/docker/docker-compose.yml` (port 8484→8000, volumes
  `/volume1/docker/coursera-offline/library`→`/data/library`,
  `/volume1/docker/coursera-offline/appdata`→`/data/app`),
  `offline_platform/docker/.dockerignore`, `offline_platform/docker/README.md`
  (deploy steps + robocopy transfer of `C:/Coursera/Archive` over SMB).
- Blocked on: NAS SSH credentials (root/admin) to create directories, transfer the
  source, build and run the container. Completion state: `NOT STARTED` for build/run
  until commands actually execute on the NAS.

## 2026-12-13 — google-data-analytics certificate verification

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform`
· Code commit: `8b784ab` · Updated: 2026-12-13.

### Objective

Verify the authenticated download of
`https://www.coursera.org/professional-certificates/google-data-analytics` contains the
real video, audio, subtitles, readings, quizzes and web assets, fix every bug found in
that path, and keep evidence. No push or deployment was authorized.

### Completion state

`INTEGRATION VERIFIED` for the downloaded archive and live audit. `TEST VERIFIED`
for the code fixes. Archive repair was applied in place; no re-download was needed.

### Evidence

- Platform job 4: `status=completed`, `message=Completed: 44 courses, 2227 lessons
  imported`, `error=""`; log ended with `1468/1468 Downloading...` and `Done :-)`.
- Archive: `C:\Coursera\Archive\google-data-analytics`; file sampling found `.mp4`,
  `.mp3`, `.srt`, `.html`, and shared CSS/JS/font assets.
- Final live audit command (exit 0): `python dl_coursera_run.py google-data-analytics
  --outdir "C:/Coursera/Archive" --spec --cookies "C:/Coursera/CourseraCookies.txt"
  --verify-only --completeness-report
  "C:/Coursera/Archive/google-data-analytics/completeness-report.json"`.
- Nine per-course reports, `complete=True` for all: `COMPLETE=618`,
  `ACCESS-RESTRICTED=192`, `UNSUPPORTED=18`, `PARTIAL=0`, `MISSING=0`,
  `NOT-APPLICABLE=0`. `ACCESS-RESTRICTED` items are locked for this account.
- Regression evidence: `ShortenedAssetTests` failed before the fix
  (`AssertionError: False is not true`) and passed after it.
- Downloader suite: `Ran 109 tests in 28.131s`, `OK (skipped=2)`.
- Backend suite: `Ran 67 tests in 2.615s`, `OK`, using `uv run --isolated --no-project
  --python 3.12 --with sqlalchemy --with pydantic --with fastapi --with uvicorn --with
  httpx --with beautifulsoup4 --with lxml`. The default Python 3.14 lacks those
  packages, so a plain run is UNAVAILABLE in this environment.
- `python -m py_compile dl_coursera_run.py dl_coursera/completeness.py` -> exit 0.
  `git diff --check` -> exit 0.

### Fix summary (`8b784ab`)

- `dl_coursera/lib/misc.py`: `safe_component()` bounds Windows filename components;
  `url_basename()` uses it.
- `dl_coursera/Downloader.py`: long paths via `\\?\`, shortened leaf names,
  `.filename-map.json`, skip-existing for non-empty files.
- `dl_coursera_run.py`: `_report_download_failures()` accepts dicts and tuples;
  `_rewrite_asset_references()` also repairs stale signed HTML basenames by matching
  the expiry/HMAC suffix; called after download.
- `dl_coursera/completeness.py`: `_has_asset()` resolves mapped shortened names.
- Tests: `test/test_misc.py`, `test/test_downloader_builtin.py`,
  `test/test_completeness.py` (signed-reference and mapped-asset regressions).

### Archive changes and limits

- 13 stored HTML files were repaired in place by
  `_rewrite_asset_references('C:/Coursera/Archive', 'google-data-analytics')`:
  `[assets] rewrote 13 HTML files for 75 shortened names`. Per-course reports under
  `completeness-report.json/` were regenerated by the final audit.
- Empty Coursera item titles still produce labels such as `01@.mp4`; the files contain
  real data, but importer/UI naming is a separate open issue.
- NAS deployment remains blocked on SSH/admin credentials. Push is not authorized.

## 2026-12-13 — Coursera DL GUI architectural evaluation

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform`
· HEAD: `a8ae47e` · Upstream: `courseradl/coursera-dl-gui` clone at
`external/coursera-dl-gui`, commit `6392631cea821ce310f032993c1051bcd496eb23`.

### Objective and completion state

Investigate whether the GPLv3 Tauri/React/Rust downloader can become a better foundation
for our offline Coursera learning platform, compare it with our implementation, and
recommend one architecture. Investigation only; no implementation was changed.

Completion state: `TEST VERIFIED` in the investigation-only sense of
`Standards/Task-Completion-Report.md` — source evidence was verified directly and no
build/application test was applicable. Reports are created but uncommitted.

### Deliverables

- `docs/engineering/coursera-dl-gui-architecture-analysis.md`
- `docs/engineering/coursera-dl-gui-feature-comparison.md`
- `docs/engineering/coursera-offline-architecture-options.md`
- `docs/engineering/coursera-offline-recommendation.md`

### Evidence and conclusion

- Upstream fetches module/lesson/item hierarchy from
  `/api/onDemandCourseMaterials.v2` (`external/coursera-dl-gui/src-tauri/src/downloader.rs:285-291`)
  but flattens it into `relative_path` strings; `CourseManifest` stores only flat tasks
  (`downloader.rs:10-41`), and the active manifest is excluded from Zustand persistence
  (`src/store/useAppStore.ts:289-303`).
- Upstream GUI has no course homepage, syllabus, module/lesson navigation, video/audio/
  reading viewer, subtitle synchronization, local progress or completion model
  (`src/components/Layout.tsx:57-79`; source-wide absence of player elements).
- Its downloader covers lecture MP4, English SRT and raw supplement HTML only
  (`downloader.rs:333`, `369-465`); PDF/VTT/multilingual claims in upstream README are
  documented-only. No timeout, retry, WhisperX or Jellyfin implementation was found.
- Our platform already implements the learner loop: `offline_platform/backend/app/models.py:29-181`,
  `offline_platform/frontend/src/pages/{LibraryPage,CoursePage,LearnPage}.tsx`,
  `offline_platform/frontend/src/components/players.tsx:61-306`, plus WhisperX and
  Jellyfin pipelines in `dl_coursera/reading_audio.py:404-674` and
  `dl_coursera/media_export/jellyfin.py:14-219`.
- Recommendation: **Option B — continue our platform**; adopt upstream ideas (native
  login UX, per-file progress, pacing controls, optional packaging) without copying
  GPLv3 source. Option C is deferred unless native desktop installability becomes a
  requirement. Option A would rebuild 27–46 weeks of already working functionality.

### Scope and limits

- Static source inspection only; upstream was not launched or authenticated.
- No legal opinion: GPLv3 vs our MIT license is flagged for owner/legal review.
- Roadmap in `coursera-offline-recommendation.md` is explicitly not authorized for
  implementation. Push/deploy remain unauthorized.

## 2026-12-13 — Downloader workspace implementation (feature/coursera-dl-gui-downloader)

State: INTEGRATION VERIFIED (backend + frontend tests and build pass; live UI verified on 127.0.0.1:8901 with a seeded demo database).

### Implemented

- Backend: `offline_platform/backend/app/services/coursera_api.py` (cookie parsing/import,
  session check, enrolled courses, slug inspection) and
  `offline_platform/backend/app/api/routes_coursera.py` (`/api/coursera/session|cookies|
  enrolled|inspect`); registered in `main.py`. Cookie contents never logged or returned.
- Frontend: `MyCoursesPage` unified dashboard (states A–E: Download → Downloading (real job
  progress, blue) → Preparing course → Start Learning (0%) → Continue Learning (XX%) →
  Review Course (100%)), `SlugDownloadPage` (slug/URL inspect, specialization selection),
  Settings "Coursera account" card with cookie import, dark/light theme with persisted toggle,
  workspace nav in `AppShell`. `LearnPage` resume now prefers the next incomplete lesson when
  the last active lesson is completed.
- Pure state logic in `src/lib/courseStates.ts` (unit-tested); no new progress store; no DB
  schema change; existing downloader/importer/player/progress systems reused.

### Evidence

- Backend: `python -m unittest discover -s tests` → 83 tests OK (16 new in
  `tests/test_coursera_api.py`), interpreter `.conda/envs/00-Ian-AI/python.exe`.
- Frontend: `npm test` → 22 passed (10 new in `src/lib/courseStates.test.ts`); `npm run build`
  (tsc + vite) OK.
- Live UI verification with screenshots: dashboard states, Continue Learning resuming the last
  active lesson via the existing player, theme toggle both ways, cookie import writing the
  configured file and live session verification reaching coursera.org (fake token correctly
  rejected), slug DL page render.

### Details

- Full report: `docs/engineering/downloader-workspace-implementation.md`.
- Not done: Playwright E2E for the new page (needs full app + real archive fixture);
  upstream-style resolution/concurrency/delay settings (CLI does not support them and
  downloader internals are off-limits without authorization).
- Push/deploy remain unauthorized.

## 2026-12-13 — Interactive login, persistent auth, specialization hierarchy (same branch)

State: INTEGRATION VERIFIED (96 backend tests OK, 22 frontend tests OK, build clean; live server verified login flow, auth status, program hierarchy with real library data).

### Implemented

- Auth: Playwright headful login reproducing the Rust GUI workflow (embedded browser at
  coursera.org/?authMode=login, poll for HttpOnly CAUTH, close, save Netscape cookies to the
  configured cookies_path, validate via adminUserPermissions.v1, store valueless metadata in
  data/auth/session.json). Endpoints /api/auth/{login,cancel,logout,status,validate}.
  Cancel/timeout paths; 409 on concurrent login; fixed a Lock-deadlock found by tests.
- Downloader integration: run_job fast-fails with "Coursera authentication failed" when the
  stored session is rejected; dl_coursera CLI unchanged.
- UI: left sidebar with account area (status/Login/Reconnect/Logout), login page with live
  phase feedback, expired-session banner on My Courses; cookie paste demoted to Advanced
  fallback.
- Hierarchy: GET /api/library/programs (metadata-driven collection grouping) + ProgramPage
  with breadcrumbs, program overview, Download All, member course cards.
- Reference: docs/engineering/rust-gui-login-analysis.md (verified Rust login facts),
  docs/engineering/interactive-login-implementation.md (full report).

### Evidence

- Backend 96 tests OK (tests/test_auth.py new); frontend 22 OK; build clean.
- Live: login POST opened Chromium at coursera.org (phase waiting), cancel closed it; status
  correctly reports the expired stored session without retry loops; programs endpoint groups
  real specializations (IBM AI Enterprise Workflow 6 courses/304 lessons etc.); screenshots
  captured of login, dashboard hierarchy and program details.
- Actual Coursera sign-in pending user interaction (credentials/MFA belong to the account
  owner). Push/deploy remain unauthorized.

## 2026-12-13 — Cover images and card alignment fix

- Backend: `GET /api/coursera/photo/{slug}?type=course|program` 302-redirects to Coursera's
  public cover (no cookies sent; 24 h cache, 1 h negative cache; 404 → initials placeholder).
  Used by My Courses, Program page when local Jellyfin artwork is absent.
- Frontend: card thumbnails now layer the Coursera cover over the initials gradient; action
  buttons (Download / Start / Continue / Review / View Courses) are bottom-anchored via
  `mt-auto` so they line up across cards in a row.
- Evidence: 103 backend tests OK (3 new photo-endpoint tests), frontend 22 OK + build clean;
  live screenshot shows real covers for IBM AI Enterprise Workflow, IBM RAG and Agentic AI,
  Google Data Analytics (9 courses) and IBM Generative AI Engineering (16 courses) with
  aligned buttons.

## 2026-12-13 — NAS deployment progress (session 2)

Branch `feature/coursera-dl-gui-downloader`, HEAD `5d2fe36` (pushed to GitHub).

- Compose paths corrected to `/volume1/docker/00-Docker/coursera-offline/` in
  `offline_platform/docker/{docker-compose.yml,README.md}`; committed and pushed as
  `5d2fe36`.
- Source copied to NAS: robocopy repo → `\\10.86.12.88\docker\00-Docker\coursera-offline\src`
  (203 files, 4.69 MB, 0 FAILED; excludes .git, node_modules, data, live_investigation etc.).
  The earlier failure was robocopy rejecting Git-Bash `//` paths; fixed by using PowerShell
  with Windows UNC paths.
- Cookies copied: `C:\Coursera\CourseraCookies.txt` →
  `\\10.86.12.88\docker\00-Docker\coursera-offline\appdata\CourseraCookies.txt`.
- SSH resolved: user `tonyfreemind` (administrators group) accepts the workstation key
  `~/workbuddy_keys/id_ed25519` after it was installed via paramiko password auth;
  `Host dgnas` entry added to `~/.ssh/config`. `admin`/`freeman`/`root` do not accept this
  password/key. sudo requires the account password (piped via `sudo -S`).
- `docker compose up -d --build` launched over SSH (background task Rtk4Jh).
- 22 GB library copy `C:\Coursera\Archive` →
  `\\10.86.12.88\docker\00-Docker\coursera-offline\library\Archive` running in background
  (robocopy /E /MT:8, task fg8kdl). Video-playback verification must wait until it finishes.
- Local DB `backend/data/platform.db` deliberately NOT copied (its settings rows would
  override container env). Fresh DB auto-imports from the mounted library.
- State: `IMPLEMENTING` — build in progress; acceptance verification (LAN UI, video
  playback, persistence, container health) not yet executed.

## 2026-12-13 — NAS deployment completed (session 2 final)

State: `INTEGRATION VERIFIED` — the platform runs on the NAS and every acceptance check was
executed from the workstation over the LAN.

### Deployment

- SSH: `Host dgnas` in `~/.ssh/config` (user `tonyfreemind`, key
  `~/workbuddy_keys/id_ed25519` installed via paramiko password auth). sudo via
  `sudo -S` with the account password; Synology sudo needs the full path
  `/usr/local/bin/docker` (secure_path does not include `/usr/local/bin`).
- Image built on the NAS by `docker compose up -d --build` (8 m 22 s, COMPOSE-EXIT=0).
- Library: full workstation library root copied to
  `/volume1/docker/00-Docker/coursera-offline/library/` — `Archive/` (4094 files,
  ~21.9 GB) plus the four sibling folders (`ibm-generative-ai-engineering`,
  `generative-ai-engineering-and-fine-tuning-transformers`,
  `mastering-openclaw-from-setup-to-real-projects`, `odc-graphs-and-networks`,
  ~14.7 GB). robocopy FAILED=0 everywhere. Cookies copied to `appdata/`.
- Key finding: the workstation `library_root` setting is `C:\Coursera` (not
  `C:\Coursera\Archive`), so the container's `/data/library` must mirror the whole
  library root. README corrected and pushed (`7e0f801`).

### Acceptance verification (executed 2026-12-13, from the workstation)

- Health: `GET http://10.86.12.88:8484/api/health` →
  `{"status":"ok","database":true,"courses":48,"lessons":2488}` after
  `POST /api/library/rescan` → `courses=48 modules=184 lessons=2488 resources=3716,
  skipped=[], errors=[]`.
- Container: `docker ps` → `coursera-offline-platform Up ... (healthy)` before and after a
  restart.
- LAN browser (Playwright headless Chromium against `http://10.86.12.88:8484`): My Courses
  dashboard renders all four specializations (Google Data Analytics 9, IBM AI Enterprise
  Workflow 6, IBM Generative AI Engineering 16, IBM RAG and Agentic AI 10) plus enrolled
  courses; `docs/screenshots/nas-deploy-dashboard.png`.
- Video playback over LAN: lesson "Welcome to the Google Data Analytics Certificate"
  (`/courses/3/learn/146`) — `<video>` src
  `/api/library/resources/5359/file`, `play()` → `paused=False`,
  `currentTime≈4.96 s`, duration 548 s, 1280×720, readyState 4; HTTP range probe →
  `206 Partial Content`, ~47 MB/s. Screenshot:
  `docs/screenshots/nas-deploy-video-playback.png`.
- Persistence: `docker restart` → health returns the same 48 courses / 2488 lessons from
  the `/data/app` bind mount (SQLite on NAS), UI 200.
- Interactive Coursera login is unavailable inside the headless container (no Playwright in
  the image); the container authenticated through the copied `CourseraCookies.txt` —
  sidebar shows "Coursera connected (User 204560597)".

### Final URL

`http://10.86.12.88:8484` (LAN only). `dgnas.pcguard.com` resolves to a public IPv6 AAAA
that is not reachable from the LAN path; use the LAN IP until a LAN DNS record exists.


## 2026-12-13 — coursera-offline-platform README redesign (publish repo)

State: `BUILD VERIFIED` — publish repo `FreemindTrader/coursera-offline-platform`, branch
`main`, commits `3d64d26` (platform sync) and `95847b8` (README redesign), pushed.

- The publish repo was 5 commits behind the working branch; the platform code
  (`offline_platform/`, `dl_coursera/`, Docker setup) was synced and its suites re-run
  there: backend 103 tests OK, downloader 104 tests OK (skipped 2), frontend 22 tests OK,
  `npm run build` clean.
- 7 fresh screenshots captured with Playwright (1440×900 @2x) from the running app
  (127.0.0.1:8000): unified-dashboard, my-courses, course-download, active-downloads,
  offline-learning, reading-and-subtitles, settings — account ID redacted; stored in
  `docs/screenshots/`.
- README completely rewritten: unified Discover→Download→Organize→Learn→Resume story,
  hero screenshot, feature groups, 6-step How It Works, Docker quick start (real port
  8484→8000, 0.0.0.0 binding, volume override example, LAN placeholder URL), Mermaid
  architecture diagram, supported-content matrix, requirements, configuration, updating,
  troubleshooting, legal note, MIT license.
- Credits classified: Based On = FLZ101/dl_coursera (MIT, fengleizZZ); Inspired By =
  Joonas12334/coursera-dl-plex-importer (no license file, no code reused),
  courseradl/coursera-dl-gui (GPL-3.0, Mubashar Hussain — UI concepts only),
  coursera-dl/coursera-dl (LGPL-3.0, verified from its LICENSE); Built With and Special
  Thanks sections added. AI-built narrative and TikTok demo link preserved.
- Open licensing question: `LICENSE.txt` in the publish repo still carries the MIT
  template placeholders ("Copyright (c) [year] [fullname]") — owner should fill them.

## 2026-12-13 — Fix: new Coursera subscriptions not shown in My Courses

State: `TEST VERIFIED` — dl_coursera commit `18b634c` and coursera-offline-platform commit
`0b6fd52`, both pushed.

- Root cause (three stacked delays): (1) `GET /api/coursera/enrolled` served a 120 s
  server-side cache (`ENROLLED_CACHE_TTL`) that nothing external invalidates — even the
  page's Refresh button re-requested the same cached payload; (2) the frontend `enrolled`
  query had no `refetchOnMount`, so revisits inside the 15 s global staleTime did not
  refetch at all; (3) worst case therefore exceeded two minutes.
- Fix: the route accepts `?refresh=1` and forwards `force=True` to `fetch_enrolled`;
  `MyCoursesPage` fetches with `refresh=1` and `refetchOnMount: 'always'` (cached data
  renders while the revalidation runs); the Refresh button invalidates a query whose fetch
  now always bypasses the cache.
- Evidence: backend 104 tests OK (new `test_enrolled_refresh_flag_bypasses_cache` proves
  `force` forwarding), frontend 22 tests OK, `npm run build` clean.
- Could not verify against live Coursera data: the stored session (cookie file and browser
  profile) has expired — "Coursera connected" in the sidebar was a cached verdict. The
  account owner must click Reconnect / log in again; afterwards the new enrollment appears
  on the next My Courses visit.

## 2026-12-14 — Redeploy enrollment-refresh fix to the NAS

State: `INTEGRATION VERIFIED`.
- Source re-synced to `/volume1/docker/00-Docker/coursera-offline/src` (8 changed files,
  0 FAILED) and `docker compose up -d --build` re-run (COMPOSE-EXIT=0).
- Verified inside the container: the route file contains the `refresh` parameter and the
  built JS bundle contains `refetchOnMount`.
- `GET /api/coursera/enrolled?refresh=1` → 200; `/api/health` → 48 courses / 2488 lessons
  (database persisted across the rebuild); container `Up (healthy)`.
- GitHub: `dl_coursera` at `f6190bf` (branch `feature/coursera-dl-gui-downloader`) and
  `coursera-offline-platform` at `0b6fd52` (branch `main`), both pushed and clean.
- Enrollments will list only after the account owner re-authenticates (stored session
  expired); My Courses then picks up new subscriptions on every visit.

## 2026-12-14 — Fix: certificate subscriptions showed only their first course

State: `TEST VERIFIED` + live API verification. Commits: dl_coursera (this one) and
coursera-offline-platform (synced), both pushed; NAS redeployed.

- Symptom: after subscribing to
  `professional-certificates/google-advanced-data-analytics` (7 courses), My Courses
  showed only `foundations-of-data-science`.
- Root cause: Coursera's `memberships.v1` creates ONE course membership for progressive
  certificate enrollments; the platform rendered enrolled courses flat, so the program
  never appeared.
- Verified against the live API: the course's `s12nIds` resolve via
  `onDemandSpecializations.v1?ids=...` to `google-advanced-data-analytics` with all 7
  member course ids. Coursera offers no readable program-enrollment endpoint
  (`onDemandSpecializationMemberships.v1` is POST-only; `programMemberships.v2` returns
  enterprise groups, not product enrollments).
- Fix: `fetch_enrolled` now expands every enrolled course into its containing programs
  (batched courses.v1 + specializations fetch) and returns
  `{'courses': [...], 'programs': [...]}`; `/api/coursera/enrolled` forwards them with
  `in_library_courses` counts. The dashboard renders online enrolled programs in
  "Specializations & Certificates" with a "Download all/remaining courses" button that
  starts a `--spec` download for the program slug. To avoid flooding (45 containing
  programs for 12 memberships), only programs whose entry (first) course is enrolled are
  shown, excluding local programs, fully-downloaded programs and duplicate titles; the
  new certificate ranks first (largest course count).
- Evidence: backend 105 tests OK (new
  `test_enrolled_forwards_programs_with_library_counts`), frontend 22 tests OK, build
  clean; live response contains `google-advanced-data-analytics courses=7`; Playwright
  screenshot shows the certificate card with "1 of 7 in your library".

## 2026-12-14 — Fix: download jobs orphaned by container restart stayed "running"

State: `TEST VERIFIED`; NAS redeploy in progress. Commits: dl_coursera `e7bbecd`
(branch `feature/coursera-dl-gui-downloader`), coursera-offline-platform `d2d534f`
(branch `main`), both pushed.

- Symptom: after the rebuild for the progress-bar fix, `/api/downloads` kept showing 9
  jobs "running" at 10.8% with no file activity in the library; progress never moved.
- Root cause: download workers are daemon threads + subprocesses inside the API process.
  The lifespan handler only ran `init_db()` and auto-import, so a container recreate
  killed every worker while the DB rows stayed `running`/`importing` forever.
- Fix: new `resume_interrupted_jobs()` in `app/services/downloads.py` re-queues any job
  left in `queued`/`running`/`importing` (message "Resumed after restart") and starts
  fresh worker threads; `lifespan` in `app/main.py` calls it at startup and logs the
  count. dl_coursera skips already-downloaded content, so re-invoking is safe.
- Evidence: backend 106 tests OK (new `test_resume_requeues_only_in_flight_jobs`) via
  the documented isolated `uv run` command. NAS rebuild + verification to be recorded
  after completion.

## 2026-12-14 — Fix: downloader subprocess failed with ModuleNotFoundError in the image

State: `INTEGRATION VERIFIED`. Commits: dl_coursera `428d988`, coursera-offline-platform
`c6c5518`, both pushed; NAS rebuilt and verified live.

- Symptom: after the download-job resume fix, every resumed job failed immediately with
  `ModuleNotFoundError: No module named 'requests'` (`dl_coursera_run.py` line 16).
- Root cause: `offline_platform/docker/Dockerfile` installed the dl_coursera package
  with `pip install --no-deps /app`, and the backend requirements do not cover the
  downloader's dependencies (requests, tqdm, Jinja2). Downloads had worked earlier only
  because dependencies had been pip-installed manually inside a previous container;
  the recreate wiped that.
- Fix: Dockerfile now runs `pip install /app` so the package installs with its declared
  dependencies from pyproject.toml.
- Also: two duplicate jobs for the same slugs (7/11 google-advanced-data-analytics,
  5/10 google-it-automation) ran concurrently against one output directory; jobs 10 and
  11 were cancelled via the API, keeping the originals.
- Evidence (live on the NAS): container `Up (healthy)`, `/api/health` ok (48 courses /
  2488 lessons), `requests/tqdm/jinja2` importable in the image, and all 9 remaining
  jobs `running` with increasing tqdm progress (e.g. job 9 microsoft-365-copilot at
  92% crawling; log tail active). Backend suite: 106 tests OK earlier in this task.

## 2026-12-14 — Fix: dashboard hotlinked Coursera's CDN for cover images

State: `INTEGRATION VERIFIED`. Commits: dl_coursera `b949194` + `2083bb4`, publish
`371409d` + `afb695e`, both pushed; NAS rebuilt and verified live.

- Request: cache specialization/course poster images on the server instead of pointing
  the browser at Coursera's CDN (very slow with 100+ cards); remote links only for
  courses not yet downloaded.
- Existing state: downloaded courses already served local artwork via
  `/api/artwork/{id}`; enrolled-online courses/programs hotlinked Coursera URLs
  (`photo_url` / `/api/coursera/photo` 302 redirect).
- Fix: new `GET /api/coursera/poster/{slug}?type=course|program` in
  `app/api/routes_coursera.py` downloads the public cover once (no cookies), stores it
  in `DATA_DIR/posters/{slug}.jpg` (persisted in appdata), and serves it locally with
  `Cache-Control: public, max-age=604800`. Negative results are remembered for 5 min so
  missing covers don't hammer Coursera. The client never receives a Coursera URL.
- Frontend: DashboardCard Thumb (online cards), OnlineProgramCard, ProgramCard/ProgramPage
  fallbacks and SlugDownloadPage now use the poster endpoint; `courseStates.ts` sets
  `photo_url` only for downloaded courses (local artwork). No CDN hotlink remains.
- Build infrastructure: removed the `# syntax=docker/dockerfile:1` directive — it made
  BuildKit fetch an external frontend image from docker.io before every build, which
  failed with NAS DNS timeouts to auth.docker.io. All Dockerfile features are built-in.
- Evidence: backend 111 tests OK (5 new poster tests), frontend 22 tests OK, build clean.
  Live: first poster fetch 10.6 s (Coursera CDN, 515 KB), repeat fetch 0.006 s from disk;
  `appdata/posters/` holds the cached images; container `Up (healthy)`; download jobs
  auto-resumed after the rebuild (12 jobs running, one completed at 100%).

## 2026-12-14 — Fix: users stuck on stale JS bundles after deployments

State: `INTEGRATION VERIFIED`. Commits: dl_coursera `8b5189f`, publish `071a2e6`, both
pushed; NAS rebuilt and verified live.

- Report: "clicked Download remaining courses, nothing on screen, though Active Downloads
  progresses." Browser inspection of the live page with the current bundle showed the
  online program cards DO render a live progress bar, percent and "View download status"
  (e.g. Google Advanced Data Analytics 13%). The user's browser was running an old cached
  bundle: the SPA shell (`index.html`) was served without cache-revalidation headers, so
  normal navigation reused the stale shell (and its old hashed bundle reference).
- Fix: the SPA fallback route in `app/main.py` now serves `index.html` with
  `Cache-Control: no-cache` (ETag still yields cheap 304s). Hashed `/assets` stay
  immutable. Future deployments are picked up by any normal reload; no hard refresh.
- Evidence: backend 111 tests OK; live response header `cache-control: no-cache` with
  ETag; container healthy; library grew 48 -> 65 courses / 2488 -> 3509 lessons as
  running spec downloads complete; 34 jobs running with increasing progress.

## 2026-12-14 — Milestone: web platform phase complete, tagged v1.1.0

State: `INTEGRATION VERIFIED`. Both repos tagged `v1.1.0` and pushed:
- `FreemindTrader/dl_coursera` @ `a18bcad` (branch `feature/coursera-dl-gui-downloader`)
- `FreemindTrader/coursera-offline-platform` @ `228a6e4` (branch `main`)

Working tree clean in both (dl_coursera has 3 untracked local PoC media files under
`live_investigation/poc/` — deliberately not committed). All code checked in; NAS runs
this exact code (65 courses / 3509 lessons, downloads auto-resume, poster cache live).

Next phase (owner decision): Android offline app to download courses to a phone for
offline viewing. Relevant building blocks already in the platform: the download job API
(`POST /api/downloads`, SSE at `/api/downloads/events`), the library/manifest APIs, and
the media streaming routes in `routes_media.py` for serving lessons to a device.

## 2026-12-15 — Phase: Android offline companion app (P0) implemented and built

State: `BUILD VERIFIED` + `TEST VERIFIED` (device acceptance NOT executed).
Commits: dl_coursera `d91fa2e` + `04e146e` (branch `feature/coursera-dl-gui-downloader`),
publish repo (android/ synced), both pushed.

- Delivered per the owner's Android APK implementation prompt: native Kotlin/Compose app
  under `android/` (4 tabs, offline-first Room cache, selective lesson sync with
  explicit "Sync Selected to Phone", WorkManager download engine with verified HTTP
  Range/206 + If-Range resume and atomic finalize, Media3 playback with local VTT
  subtitles and resume position, progress reconciliation policy with tests, sanitized
  offline readings with cached assets, LAN-only cleartext allowlist in
  network_security_config).
- Verified backend contract first (android/docs/API-CONTRACT.md): ModuleOut has no id,
  ResourceOut has no size (estimates flagged incomplete), ProgressOut carries
  updated_at, resource file endpoint returns 206/Accept-Ranges/Last-Modified (live
  test + new automated test `test_video_resource_supports_http_range_resume`).
- Toolchain: JDK 17 (Temurin) + Android SDK 34 installed under workspace `toolchain/`
  (untracked). Note: Gradle transform caches inside the CodeBuddy workspace fail on
  directory renames ("Could not move temporary workspace") — building requires the
  default GRADLE_USER_HOME (`~/.gradle`), which works.
- Evidence: `./gradlew :app:assembleDebug :app:testDebugUnitTest` → BUILD SUCCESSFUL;
  app-debug.apk 21.5 MB; 18 JVM tests OK (SelectionEstimator, ProgressReconciler,
  ServerUrlValidation). ProgressReconciler bug found by tests and fixed (push decision
  compares reconciled state to the server). Backend 112 tests OK.
- NOT executed: on-device/emulator acceptance scenario (airplane-mode playback, real
  progress sync round-trip) — needs a phone or emulator; listed as the next step.

## 2026-12-15 — Fix: wrong subtitles on second and later lesson videos

State: `BUILD VERIFIED` + `TEST VERIFIED` (on-device acceptance still pending).

Owner report: "first video of the course has right subtitle but the second video is
wrong" (examples: RAG & Agentic AI Professional Certificate overview; "What are
Generative AI Models?").

Investigation ruled out (evidence in this task's session log):
- Backend `/api/library/lessons/{id}/subtitles` returns distinct, topically correct
  content per lesson (verified live for lessons 1369/1371/1373/1374/1331).
- Archive video<->SRT pairing correct (durations match per lesson).
- NAS DB resource paths are per-lesson folders.

Root causes fixed:
1. Web: `LearnPage.tsx` rendered `<LessonView>` without a `key`, and `VideoLesson`
   never calls `load()`. On SPA navigation between lessons React reused the same
   `<video>`/`<track>` DOM nodes; browsers do not re-run resource selection when
   `<source src>`/`<track src>` attributes change, so subtitle (and media) stayed
   stale from the first lesson. Fix: `key={activeLesson.id}` on `LessonView`
   (also resets the `resumed` playback-position state per lesson).
2. Android: `PlayerScreen.kt` picked `firstOrNull` subtitle row and always declared
   `MimeTypes.TEXT_VTT`. If a raw `.srt` "subtitle" resource row existed (full-mode
   download) and sorted first, it was fed to ExoPlayer as VTT. Fix: prefer the
   server-converted VTT companion (synthetic negative resourceId, `.vtt` file), then
   `.vtt` files; declare `APPLICATION_SUBRIP` for `.srt` files.
3. Android `FileDownloader.kt`: resume checked `Content-Range.startsWith("bytes=N-")`
   but Starlette emits `bytes N-M/total` (space), so every resume restarted from 0.
   Fix: `parseContentRangeStart()` accepts both forms.

Verification: frontend `npm test -- --run` 22/22 OK, `npm run build` OK;
Android `./gradlew :app:assembleDebug :app:testDebugUnitTest` BUILD SUCCESSFUL,
18/18 JVM tests OK, app-debug.apk 21.5 MB. NAS redeploy required (frontend changed).

## 2026-12-15 — Android My Courses UI (web parity) + stuck-download fix

State: `TEST VERIFIED` (on-device acceptance still pending).

Owner requirements: Android UX must equal the web app exactly; sections ordered
Specializations & Certificates -> Enrolled courses -> Downloaded courses; whole
specialization downloads in one go; 4-per-row web grid flows into 2-per-row on phone;
fix "develop generative ai applications get started" stuck at pending.

1. Stuck-pending root cause FIXED: `SyncWorker` had no `(Context, WorkerParameters)`
   constructor and no `WorkerFactory` was configured, so WorkManager could not
   instantiate the worker on-device; Room rows stayed QUEUED forever. Added a custom
   `WorkerFactory` in `CourseraOfflineApp.workManagerConfiguration`. Also: stale RUNNING
   rows are requeued at run start, worker cancellation now requeues (not FAILED), and
   progress is written to Room in 256 KB/5% batches so the Downloads screen shows real
   bytes instead of "pending…".
2. My Courses parity: new `MyCoursesScreen` (port of `MyCoursesPage.tsx`), `ProgramDetailScreen`,
   `CourseCardModel.kt` (port of `courseStates.ts` + program logic), NAS poster thumbnails
   with initials fallback, 2-column grid. Sections, card states, badges and action buttons
   (Download / Cancel download / Retry download / Start-Continue Learning / Review Course /
   View import status / Download all courses / Download remaining courses / All courses in
   your library) match the web exactly.
3. Whole-specialization downloads: OnlineProgramCard "Download all courses" POSTs the
   specialization URL to `/api/downloads` (NAS downloads all courses in one job, same as
   web); ProgramDetail "Sync all N courses to phone" enqueues every lesson of every course
   in the program (`LibraryRepository.enqueueWholeCourses`).
4. New APIs in `CourseraApi`: `/api/library/programs`, `/api/coursera/enrolled`,
   `/api/auth/status`, `/api/settings`, `/api/downloads` (+cancel/retry), `/api/coursera/poster`.
   4 s job polling mirrors the web dashboard.
5. Verified: `gradlew :app:assembleDebug :app:testDebugUnitTest` BUILD SUCCESSFUL; 28/28
   JVM tests OK (incl. 9 new parity tests in `CourseCardModelTest`). Not yet executed:
   on-device acceptance (pending fix, program sync, poster rendering).

## 2026-12-15 — Android emulator setup on the workstation (BLOCKED on WHPX)

State: `BLOCKED` — one admin action outstanding.

- Installed into workspace `toolchain/android-sdk`: `emulator` 37.3.10 and
  `system-images;android-34;google_apis;x86_64` (5.3 GB via sdkmanager). AVD
  `coursera_test` (pixel_5) created at `~/.android/avd/`.
- QEMU crashed loading `api-ms-win-crt-utility-l1-1-0.dll` (missing UCRT forwarder
  DLLs on this Server 2025 install). Fix: prepend
  `C:/Program Files\dotnet\shared\Microsoft.NETCore.App\6.0.28` (bundles the full
  api-ms-win-crt-* set) to PATH before launching `emulator.exe`. Verified to get
  past the loader error.
- Boot now fails with "x86_64 emulation currently requires hardware acceleration":
  `Hyper-V` is detected but the `HypervisorPlatform` (Windows Hypervisor Platform)
  optional feature is not enabled. Enabling requires admin; CodeBuddy runs
  non-elevated and the sandbox was ruled out (same failure with sandbox off).
- Unblock step (owner, elevated PowerShell):
  `DISM /Online /Enable-Feature /All /FeatureName:HypervisorPlatform /NoRestart`
  then reboot. Retry boot command (Git Bash):
  `PATH="/c/Program Files/dotnet/shared/Microsoft.NETCore.App/6.0.28:$PATH"
  ANDROID_SDK_ROOT=<ws>/toolchain/android-sdk <ws>/toolchain/android-sdk/emulator/emulator.exe
  -avd coursera_test -no-window -gpu swiftshader_indirect -no-snapshot -no-audio
  -no-boot-anim -memory 3072 -cores 4`
  then `adb install` app-debug.apk and drive the UI via adb screencap.

## 2026-12-15 — Emulator unblocked; SyncWorker FGS crash fixed (owner-reported sync bug)

State: `INTEGRATION VERIFIED` on the emulator. Commit `da35bff`
(branch `feature/coursera-dl-gui-downloader`), local only, not pushed.

### Emulator unblocked

- `HypervisorPlatform` was enabled with DISM in an elevated session and the
  workstation rebooted. `emulator-check accel` → exit 0, `WHPX(10.0.26100) is
  installed and usable`. AVD `coursera_test` boots to Android 14 and reaches the
  NAS at `http://10.86.12.88:8484` (connection test: 95 courses / 5833 lessons).
- Emulator notes: `adb exec-out screencap -p` returns a black frame on this
  gfxstream setup — capture with `adb shell screencap /sdcard/x.png` + `adb pull`
  instead. Program/course detail screens hide the bottom tab bar; drive them by
  back-navigation or uiautomator dump bounds.

### Owner-reported bug: "sync specialization exits the app; downloads stay in queue"

1. **Root cause (crash, fixed in `da35bff`):** when the download worker actually
   runs, `SyncWorker.setForeground()` starts WorkManager's
   `SystemForegroundService` with `FOREGROUND_SERVICE_TYPE_DATA_SYNC`, but the
   merged manifest declared that service with **no** `foregroundServiceType`.
   On API 34 `startForeground` throws `IllegalArgumentException: foregroundServiceType
   0x00000001 is not a subset of foregroundServiceType attribute 0x00000000`,
   the app process dies, WorkManager restarts the service and it crashes again in
   a loop. Captured verbatim from logcat on the emulator.
   Fix: app manifest overrides the service element with
   `android:foregroundServiceType="dataSync"` + `tools:node="merge"` (verified in
   the merged APK manifest: `foregroundServiceType(0x01010599)=0x00000001`).
2. **Second stall (configuration, not a code bug):** `SyncWorker.enqueue` applies
   `NetworkType.UNMETERED` when Settings > "Wi-Fi only downloads" is on (default).
   The emulator sits on a metered cellular network, so the worker stayed
   ENQUEUED and all 110 Room rows stayed QUEUED (verified by reading
   `coursera-offline.db` via `run-as ... sqlite3`: 110 QUEUED, 0 RUNNING).
   Toggle the setting off (or use Wi-Fi) for the worker to run.
3. **Emulator acceptance after the fix:** tapped "Sync all 10 courses to phone"
   → Home banner "Syncing: 110 file(s) in progress"; DB showed
   `DONE=4 (23.1 MB), RUNNING=2 (181 MB and increasing), QUEUED=105`, app process
   alive, no AndroidRuntime entries. One row FAILED with "unexpected end of
   stream" (transient transfer drop; Retry available).
4. `:app:assembleDebug` and `:app:testDebugUnitTest` exit 0 after the change.

### Still open

- Publish-repo (`coursera-offline-platform`) `android/` copy of the manifest fix
  is not synced.
- Full 110-file transfer completion and airplane-mode playback acceptance are
  still pending (multi-GB over Wi-Fi).

### Follow-up: transient transfer failures now retried (`1607088`)

- Emulator acceptance exposed a second defect: the NAS (running ~30 concurrent
  crawler jobs) intermittently drops mid-stream connections; every drop
  permanently FAILED the resource ("unexpected end of stream"), 10 rows in the
  first minutes although a direct Range probe to the same endpoint returned a
  healthy 206.
- `SyncWorker.process` now retries each transfer up to 3 attempts (2 s / 4 s
  backoff); Range + If-Range resume makes retries cheap. Cancellation
  propagates unchanged. Re-run on the emulator: previously FAILED files
  completed, `DONE=18 (178.6 MB), RUNNING=2, FAILED=0` and the app stayed
  alive with no AndroidRuntime entries.

## 2026-12-15 — Device key authentication (owner request: pair on LAN, no user/password remotely)

State: `INTEGRATION VERIFIED` on the emulator against a locally enforced backend.
Branch `feature/coursera-dl-gui-downloader`, commits on top of `2334c92`, local only.

### What was built

- **Backend** (`offline_platform/backend`): `services/device_pairing.py` +
  `api/routes_device.py` + `Device`/`DeviceSession` models. `POST /api/device/pair`
  is private-LAN-gated (HTTP 403 otherwise) and generates an ECDSA P-256 key pair
  per device — only the public key is stored; the private key is transferred once.
  `POST /api/device/challenge` (single-use 120 s nonce) and
  `POST /api/device/verify` (signature over the nonce → bearer session token,
  sha256-hashed in `device_sessions`, default TTL 720 h).
  `GET /api/device/devices` / `DELETE /api/device/{id}` are LAN-only revocation.
- **Enforcement**: `device_auth_guard` dependency on all guarded API routers. Inactive
  unless `OFFLINE_PLATFORM_DEVICE_AUTH=1`; with `OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST=1`
  (default) loopback/private clients bypass, remote clients require
  `Authorization: Device <token>`. `/api/health` and `/api/device/*` stay open.
- **Android**: `DeviceAuthSigner` (pure JVM, `SHA256withECDSA` over PKCS#8),
  `DeviceKeyStore` (DataStore: device id/name/private key/token+expiry),
  `DeviceAuthClient` (pair/challenge/verify, all network work on `Dispatchers.IO`),
  `DeviceAuthInterceptor` (attaches the token; one automatic re-auth on 401),
  wired into `AppContainer.authedClient`/`downloadClient` (Retrofit, SyncWorker
  downloads, subtitle companions, ReadingScreen fetches). Settings gained a
  "Device key pairing" section (Pair with server / Remove key / status).
  `network_security_config` now also allows cleartext to `10.0.2.2` (emulator host
  alias, development only).
- Python backend needs `cryptography>=42` (added to requirements.txt; install into
  the NAS deployment venv on next deploy).

### Evidence

- Backend: `python -m unittest discover -s tests` → **122 tests OK** (incl. 10 new
  `tests/test_device_auth.py`: LAN gating, key transferred once, roundtrip +
  single-use nonce + wrong key 401, revocation, pairing limit, enforcement
  matrix). Env note: backend tests run in a fresh `.venv` inside
  `offline_platform/backend` (system Python 3.14 lacks the deps).
- Android: `:app:assembleDebug` + `:app:testDebugUnitTest` exit 0 (4 new signer
  tests: roundtrip, message sensitivity, tamper rejection, CRLF PEM tolerance).
- **Live integration (enforcement ON, LAN trust OFF, so every request needs a
  token)**, server log verbatim: `GET /api/library/courses/20 401` →
  `POST /api/device/pair 200` → `GET /api/settings 401` →
  `POST /api/device/challenge 200` → `POST /api/device/verify 200` →
  `GET /api/settings 200` → `GET /api/library/programs 200` →
  `GET /api/coursera/enrolled 200` → poster/download calls 200. The UI showed
  "Paired (device 1) — private key stored on this phone". This proves the
  cross-language signature compatibility (Android `java.security` → Python
  `cryptography`).
- Integration defect found and fixed during acceptance: the pairing/verify calls
  initially ran on the main thread (`NetworkOnMainThreadException`); all
  `DeviceAuthClient` network work now runs on `Dispatchers.IO`.

### Still open

- Publish-repo sync of both the manifest fix and this feature is pending.

## 2026-12-15 — Device-auth backend deployed to dgnas (live) + emulator acceptance

State: `INTEGRATION VERIFIED` against the live NAS. Commits `eeca61b` + `741c3a0`
(compose flag), local only. Owner authorized the deployment and supplied the
`tonyfreemind` sudo password, now recorded in
`Z:/020-AiCompanyV5/Infrastructure/SECURITY-CREDENTIALS-dgnas.md` (owner-requested
single location; never copy it into repositories, logs or transcripts).

### Deployment

- Transfer path changed from the previous SMB robocopy (SMB now unreachable from
  the workstation, error 53) to `scp -O` over SSH — the Synology SFTP subsystem
  rejects absolute `/volume1` targets, the legacy SCP protocol works.
- Files synced (hash-verified against the NAS tree, which was otherwise current):
  `backend/app/{main,models,config}.py`, `backend/app/api/routes_device.py`,
  `backend/app/services/device_pairing.py`, `backend/requirements.txt`,
  `backend/tests/{test_device_auth,test_api}.py`,
  `docker/docker-compose.yml` (now sets `OFFLINE_PLATFORM_DEVICE_AUTH: "1"`).
- Rebuild: `docker compose up -d --build` in compose project **`docker`** (the
  container was originally created from `offline_platform/docker/` as the compose
  working directory — running from `src/` creates a conflicting second project).
  2 m 2 s, container recreated, `Up (healthy)`.
- Container verified: `cryptography 51.0.1` installed, `OFFLINE_PLATFORM_DEVICE_AUTH=1`.
- Live API: `/api/health` 200 with **95 courses / 5833 lessons** (DB intact across
  the rebuild), `/api/device/devices` 200, `/api/library/courses` 200 (LAN bypass).
- LAN browser exemption re-confirmed at the owner's request: tokenless requests to
  `/`, `/api/library/courses`, `/api/library/programs`, `/api/settings`,
  `/api/downloads` all return 200 from the workstation, and a Playwright headless
  Chromium against `http://10.86.12.88:8484` renders the full dashboard
  (specializations, Coursera connected sidebar) with no auth errors — same-network
  browsers never need a device key.

### Emulator acceptance against the live NAS

- App re-pointed at `http://10.86.12.88:8484`, paired again: "Paired (device 1)"
  — `sdk_gphone64_x86_64`, visible in `/api/device/devices` with `last_used_at`.
- Strict-mode proof: with `OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST=0` temporarily
  set (every request needs a token, the cellular-equivalent condition), the
  container log shows the automatic transparent re-auth:
  `GET /api/settings 401 → POST /api/device/challenge 200 →
  POST /api/device/verify 200 → GET /api/settings 200 →
  /api/library/programs 200 → /api/coursera/enrolled 200 → /api/downloads 200 ×N`,
  and My Courses rendered fully in the app. LAN trust was then restored to the
  default (override removed, container recreated, env re-verified).

### Operational note (recorded decision)

- With the default `LAN_TRUST=1`, clients whose traffic reaches the NAS from a
  private-range source are exempt from the token. If the phone's cellular path
  terminates over WireGuard, its source address is a private 10.x peer address and
  the bypass would apply; if it terminates via the public address (ddns-go /
  IPv6 AAAA), enforcement applies as intended. If key enforcement is ever wanted
  for the WireGuard path too, set `OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST: "0"`
  in the NAS compose and accept that LAN browser access also needs pairing
  (the web UI cannot sign challenges yet).

## 2026-12-16 — LAN full-speed downloads + full visual acceptance pass on live NAS

State: INTEGRATION VERIFIED (app functions exercised on emulator against live dgnas)

### LAN full-speed download (commit fbe1e70)

- New `android/.../download/DownloadLanes.kt`: lane decision = queue size when the
  network is unmetered or the server host is a private address, else the user
  concurrency setting. `SyncWorker.doWork` computes `isUnmeteredNetwork()` via
  ConnectivityManager and sizes the Semaphore from that.
- Settings label now "Download concurrency (cellular/remote)" with a note that LAN
  transfers are always full-parallel.
- Tests: `DownloadLanesTest` (5 JVM tests) pass; `:app:testDebugUnitTest` and
  `:app:assembleDebug` exit 0 (run before commit).
- Live proof on dgnas (10 Gb LAN, Wi-Fi 6 emulator): DB showed 7 simultaneous
  RUNNING rows (previous cap was 2); 220 videos (3544 MB) completed, FAILED=0.

### Visual functional pass (emulator vs http://10.86.12.88:8484)

- Playback: lesson "Course Introduction" (course 19, Build RAG Applications) played
  via Play button; video frames + subtitles render; confirmed advancing (later
  slide + new subtitle line vs first screenshot).
- Progress persistence: `pending_progress` accumulated 21 position entries
  (8.5s → 118.4s) for lesson 1369; `Settings → Sync Progress Now` pushed them —
  NAS `/api/progress/lessons/1369` then returned
  `{"completed":true,"position_seconds":172.401}` and the local queue drained to 0.
  App showed "Progress synced: 31 change(s)".
- Course/specialization progress reflected everywhere after sync: My Courses
  "IBM RAG and Agentic AI — 1%", spec page "Learning Progress: 3%", course detail
  "1/33 lessons · 3%", Home offline card "1/33 lessons · 3%" with progress bar.
- Reading screen: "Read" on "Course Overview" renders the full HTML article
  correctly (verified text). Minor: an empty audio player (0:00/0:00) shows at the
  top of the reading WebView — narration audio is not part of the videos-only
  download; harmless but could be hidden.
- Downloads screen: storage summary (3548 MB used · 1 GB free), Completed list with
  per-file Delete; Delete on a 10 MB entry removed it from the list. Cosmetic:
  entries display the raw filename ("video: 01@.mp4") instead of the lesson title;
  storage total does not refresh immediately after delete (updates on next visit).
- Settings screen: pairing status "Paired as \"sdk_gphone64_x86_64\" (device 1)",
  toggles, concurrency buttons, pairing explainer all render correctly.
- Emulator automation notes: `screencap` needs device-side save + pull (Git Bash
  mangles /sdcard paths unless MSYS_NO_PATHCONV=1); two BACK presses from a detail
  screen can exit the app — navigate with bottom tabs instead; use
  `uiautomator dump` for exact tap coordinates (Compose views are invisible to
  screenshot-based estimates).

### Still open

- Airplane-mode offline playback + progress round-trip after reconnect (long-
  standing acceptance item; the pieces verified above suggest it will hold).
- APK install on the owner's phone (owner action).
- Readings are REMOTE (306 subtitle/reading items not queued) — reading lessons
  currently fetch content on demand; offline reading of non-downloaded lessons
  unverified.
