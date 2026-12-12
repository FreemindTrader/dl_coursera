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
