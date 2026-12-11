# Task state

Repository: `FreemindTrader/dl_coursera` · Branch: `fix/complete-coursera-supplements` · Base commit: `9014134` · Updated: 2026-12-11

## Current objective

Make every downloadable Coursera item complete and usable offline: supplemental pages must
open with all images, narration audio, tables, lists, code blocks and shared resources;
downloads must not leave silent gaps; unsupported or restricted item types must stay
reported with title, type and reason; a per-item completeness report must be produced.
Commit locally; no push.

## Completion state

`INTEGRATION VERIFIED`. 83 unit tests pass, and a full authenticated download of
`develop-generative-ai-applications-get-started` finished with exit code `0` and a live
audit of `items=44 complete=33 partial=0 missing=0 unsupported=8 restricted=3`. The same
archive audited offline without cookies gives identical totals.

## Completed

- `markup.sanitize_asset_name()` / `normalize_asset_names()`: Windows/SMB-safe names,
  URL-extension fallback, per-folder case-insensitive uniqueness (`name (2).ext`).
- `CML.to_html()` keeps `<img>` `alt`, `width`, `height`, `title`, `class` and a quoted
  `src`; the crawler normalizes assets before rendering, so HTML names match files.
- `DownloaderBuiltin` writes `<file>.part` and renames on success; partial files are removed
  on failure. `download()` returns failed tasks; the CLI logs them and exits non-zero.
- New `dl_coursera/completeness.py`: live and cached inventories, per-item status,
  missing-asset detection with percent-decoding, content counts, JSON report.
- Crawler records unsupported, locked and non-crawled items in `course['skippedItems']`
  with module/lesson context, so offline audits keep their titles, types and reasons.
- CLI: `--verify-download`, `--verify-only`, `--completeness-report`; `--verify-only` runs
  without cookies, and specialization runs audit each child course separately.
- Tests: `test/test_markup_assets.py` (12) and `test/test_completeness.py` (12 including
  default report path, CLI exit codes, skipped-item inventory).
- Docs: README, DEVELOPMENT, ARCHITECTURE, DECISIONS, KNOWN-ISSUES, TESTING and
  `COURSERA_COMPLETENESS_REPORT.md`.

## Verification evidence

- `python -m unittest discover -s test -t .` → `Ran 83 tests in 15.547s`, `OK (skipped=2)`.
- `python -m compileall -q dl_coursera dl_coursera_run.py` → exit 0.
- `git diff --check` → exit 0.
- Full authenticated run → exit 0 after `9m 56s`; 16 MP4, 16 SRT, 15 MP3, 17 HTML, 2 PNG,
  598 MB; zero failed tasks and zero `.part` files.
- Live report `validation_coursera_completeness/completeness-report-live.json` and offline
  report `completeness-report-cache.json` agree exactly.
- Old partial archive audit still reports 13 `PARTIAL` and 16 `MISSING`, proving detection.

## In progress

- Implementation, tests, docs and the completeness report were committed locally as
  `2fd93c8` on `fix/complete-coursera-supplements`.

## Next executable step

1. Do not push or open a pull request without explicit authorization.
2. Re-run `--verify-only` after any future download to re-check the archive.

## Blocked decisions required from owner

- `ungradedLti` labs and `coach` items have no downloadable payload; they can only be
  reported.
- Provide a fresh cookies file only if another full authenticated run is required.
- SKYBOX/Plex/Jellyfin application playback remains outside this task.
