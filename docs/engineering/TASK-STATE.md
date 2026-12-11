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

Task 1: `TEST VERIFIED` (implementation, 100 unit tests, CLI runs and a real metadata-only
export). Task 2: `NOT STARTED`.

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

## Verification evidence

- `python -m unittest discover -s test -t .` → `Ran 100 tests in 20.146s`,
  `OK (skipped=2)`.
- `python -m compileall -q dl_coursera dl_coursera_run.py` → exit 0.
- `git diff --check` → exit 0.
- Refreshed the real crawl cache for `develop-generative-ai-applications-get-started`
  (metadata only): course description, partner `IBM`, `promoPhoto` 1200x1200 and module
  descriptions all present.
- Metadata-only export → exit 0; 16 episodes in 3 seasons, 20 NFO written, poster and
  fanart written, 16 thumbnails extracted. `validate_library(require_media=False)` →
  `ok=True`, 0 errors. Second run → 0 written / 20 unchanged.
- Sample evidence: `../validation_jellyfin_nfo/` (`validation-report.json`).
- Certificate organisation verified with a fixture spec through the real CLI: 2 seasons,
  4 episodes, 7 NFO files, exit 0. A missing middle course keeps season 2 as season 2.

## In progress / next executable steps (Task 2)

1. Verify `C:\Coursera\CourseraCookies.txt` against the API.
2. Fetch the certificate cache for `ibm-rag-and-agentic-ai` (10 courses, verified order).
3. Download all 10 courses into `C:\Coursera\Archive\ibm-rag-and-agentic-ai` with
   `--spec`, `--download-reading-audio`, `--verify-download`; audit each course.
4. Export with `--jellyfin-organization certificate --media-profile jellyfin` and verify
   with FFprobe, NFO parsing, artwork dimensions and season/episode structure.
5. Write the certificate download/export report; commit locally.

## Blocked decisions required from owner

- Push or pull request: not authorized.
- Jellyfin server scan/playback: no server available here; structural validation only.
