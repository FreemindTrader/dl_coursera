# Task state

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/media-library-export` · Base commit: `aed415a` · Updated: 2026-12-11

## Current objective

Add an optional, non-destructive media-library export subsystem to `dl_coursera`,
integrating the useful behaviour of `coursera-dl-plex-importer` without copying its
unlicensed code: SKYBOX (MP4 + external ASS/SRT), Plex and Jellyfin (MKV with embedded
subtitles), seasons/episodes, assets, incremental/dry-run/conflict-safe exports, and
export-only operation without Coursera authentication. Commit locally; no push.

## Completion state

`TEST VERIFIED`. 58 unit tests pass, all three profiles were exercised against the saved
real course, and the source archive was proven unchanged. SKYBOX/Plex/Jellyfin
application playback and a full authenticated course run remain unverified.

## Completed

- New `dl_coursera/media_export/` package: metadata, naming, subtitles, profiles, muxer,
  validator, assets, manifest, organizer, CLI.
- One course = show, module = season (or `--media-season-mode course`), playable item =
  episode, ordered from `.cache/crawl.json` with `NN@` prefix fallback.
- SKYBOX profile: original container copied, external ASS/SRT, audio-only MP4 reused.
- Plex/Jellyfin profiles: stream-copied MKV with embedded ASS/SRT; `und` when no language
  is known; MKVToolNix preferred, FFmpeg fallback; no burn-in.
- Assets: per-episode HTML/PDF/ZIP copies, shared `resource/` tree once per show, local
  HTML links rewritten in copies only; verified 3 refs, 0 missing.
- Incremental export via source fingerprints and `media-library.json`; stable names;
  conflicts preserved; `--media-replace` explicit; hardlink mode with copy fallback;
  dry-run writes nothing.
- CLI: `--export-media-library`, `--media-export-only`, `--media-source`,
  `--media-profile`, `--media-output`, `--media-dry-run`, `--media-copy-mode`,
  `--media-embed-subtitles`, `--media-season-mode`, `--media-replace`. Export-only
  bypasses login; `--cookies` and `slug` are optional in that mode.
- README, DEVELOPMENT, ARCHITECTURE, DECISIONS, KNOWN-ISSUES and TESTING updated.
- 58 tests pass: `Ran 58 tests / OK (skipped=2)`.
- Real export: SKYBOX MP4+ASS/SRT, Plex/Jellyfin MKV with h264+mp3+ass+subrip, durations
  `265.944` / `29.376 s`; second run reused both episodes; 105 source files unchanged.
- Source attribution and licensing finding documented: no LICENSE file, code not reused.

## In progress

- Implementation, tests and documentation committed as `b7aa20a`; the engineering report
  (`COURSERA_MEDIA_LIBRARY_INTEGRATION.md`) and this state update are committed next.

## Next executable step

1. Commit the report and task-state update on `feature/media-library-export`.
2. Do not push or open a pull request.

## Blocked decisions required from owner

- Provide a valid cookies file or `DL_COURSERA_COOKIES_BASE64` for a full authenticated
  download+export run.
- Provide Plex/Jellyfin/SKYBOX application access for actual library scan/playback tests.
- Provide MKVToolNix time on a machine where `mkvmerge` is installed if that path must be
  proven beyond unit tests.
