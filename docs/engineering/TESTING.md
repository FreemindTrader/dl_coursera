# Testing evidence: reading narration, media export and download completeness

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/jellyfin-nfo-and-ibm-certificate` · Base commit: `0457d23` · Date: 2026-12-11

## Environment

- Runtime/test Python: 3.14.6 on Windows.
- FFmpeg/FFprobe: 9.0.2 full build, on `PATH`. MKVToolNix is not installed.
- Optional alignment environment: isolated Python 3.12 venv at workspace `.venv-whisperx`,
  `whisperx==3.8.6`, NLTK `punkt_tab` downloaded into that venv. The CLI runtime
  dependencies were installed into the same venv for the local integration check.

## Commands and verbatim results

| Command | Result |
|---|---|
| `python -m unittest discover -s test -t .` | `Ran 102 tests in 19.508s` — `OK (skipped=2)` |
| `python dl_coursera_run.py --help` | exit 0; lists the audio, media-export, Jellyfin and completeness flags |
| `python -m compileall -q dl_coursera dl_coursera_run.py` | exit 0 |
| `git diff --check` | exit 0; no whitespace errors |
| Metadata-only Jellyfin export (real course archive) | exit 0; `20 NFO written`, `16` thumbnails, `poster=yes fanart=yes` |
| Second metadata-only run | `0 NFO written, 20 unchanged`; `0 exported, 16 kept` |
| `jellyfin.validate_library(show, require_media=False)` | `ok=True`, 16 episodes, 16 episode NFOs, 0 errors |
| Artwork dimensions | poster/fanart 1200x1200; thumbnail 1280x720 JPEG |
| Certificate CLI (fixture spec, offline) | exit 0; 2 seasons, 4 episodes, 7 NFO files |
| Full authenticated download + `--verify-download` | exit 0 after `9m 56s`; 16 MP4, 16 SRT, 15 MP3, 17 HTML, 2 PNG, 598 MB; 0 failed tasks, 0 `.part` files |
| Live audit of the full run | `items=44 complete=33 partial=0 missing=0 unsupported=8 restricted=3` |
| Offline audit of the same archive (no cookies) | identical totals, `inventory=cache` |
| Live vs cache report comparison | per-item statuses and missing assets identical |
| Old partial archive audit | `items=33 complete=4 partial=13 missing=16` (correctly reports the spot-download gaps) |
| Rendered table check | `Reading: Comprehensive Guide` has 4 tables; 14 `<th>` cells with text such as `Term`, `Definition`, `Examples/Use Cases` |
| `validate_real_export.py` SKYBOX/Plex/Jellyfin | all profiles exit 0; 2 entries each; source archive 105 files unchanged |
| SKYBOX real export | `S01E01/E02` MP4 + ASS + SRT, durations `265.944` / `29.376 s`, audio mp3 present, no subtitle stream, HTML 3 refs checked / 0 missing |
| Plex/Jellyfin real export | MKV with h264 + mp3 + ass + subrip tracks, durations `265.944` / `29.376 s` |
| Incremental second SKYBOX run | `0 new, 2 reused, 0 asset(s), 0.0 MiB`; both statuses `unchanged` |
| SRT/ASS byte comparison | source and SKYBOX copy identical (`srt_bytes_identical=true`, `ass_bytes_identical=true`) |
| Embedded subtitle timing | extracted Plex SRT first cue equals source (`00:00:00,060 --> 00:00:04,320`) |
| Conflict test | differing destination preserved, status `conflict`; `--media-replace` restores source bytes |
| Real FFmpeg mux language test | embedded `en` subtitle reports language `eng` |
| `validation_second_lesson/verify_postprocess.py` (WhisperX venv) | `course-overview cues=69 coverage=1.000 unresolved=0 max_cue=6.00`; `about-this-optional-lesson cues=8 coverage=1.000 unresolved=0 max_cue=6.34` |
| FFprobe audio-only MP4 | `265.944 / 265.944 s` and `29.376 / 29.376 s`, delta 0.0; h264 + mp3 |
| Full certificate download (`ibm-rag-and-agentic-ai`, `--spec`, `--verify-download`) | exit 0 after `1h 9m 34s`; 358 tasks, 0 failed; 3.84 GiB = 110 MP4, 110 SRT, 110 HTML, 86 MP3, 52 PNG |
| Offline spec audit (`--verify-only --spec`) | exit 0; 418 items: 220 complete, 0 partial, 0 missing, 42 unsupported, 156 access-restricted |
| Certificate Jellyfin export | exit 0 after `2m 18s`; 110 episodes, 10 seasons, 121 NFO, 110 thumbnails, 0 conflicts |
| Certificate export verification (`validation_ibm_jellyfin/verify.json`) | `ok=True`, 0 errors, 1 warning; 110/110 MKVs H.264 + AAC + SubRip; season counts 16, 8, 8, 6, 9, 16, 15, 14, 15, 3 |
| Certificate artwork | show poster 600x600, fanart 1200x1200, 10/10 season posters 1200x1200 or 1024x1024 WebP, thumbnails 1280x720 |
| Episode duration check | 109/110 exact; `S06E07` 0.761 s over its last subtitle cue, video/audio packets identical to source |

## Coverage notes

- The narration/media tests cover branch selection, signed-URL extension handling, audio task
  creation, HTML audio player, cache invalidation, CLI flags, WhisperX mapping with a fake
  module, all-word preservation with sentence-level confidence, unresolved reporting,
  SRT/ASS writing and two-line wrapping, MP4 command construction and exact duration.
- Media-export tests cover metadata ordering, duplicate titles, safe names, byte-aware
  truncation, reserved names, subtitle language association, HTML dependency rewriting,
  skybox copy, Plex embedding, mkvmerge/FFmpeg commands, fallback, real language metadata,
  dry run, hardlink, incremental reuse, conflict preservation, explicit replace, export-only
  CLI without cookies, and rejection of outputs inside the archive.
- Two authenticated API tests are skipped because `DL_COURSERA_COOKIES_BASE64` is unset.
- Completeness tests cover asset-name sanitization/extension/uniqueness, `<img>` attribute
  preservation, atomic `.part` downloads, percent-decoded local references, per-item
  statuses (`COMPLETE`/`PARTIAL`/`MISSING`/`UNSUPPORTED`/`ACCESS-RESTRICTED`), content
  counts, report JSON writing, default report location, and CLI exit codes.
- Jellyfin/NFO tests cover XML escaping, integer `season`/`episode`/`runtime`, omitted
  optional fields, idempotent generation, orphan/missing NFO detection, PNG/JPEG/WebP
  dimension sniffing, poster/fanart/backdrop rules, byte-stable artwork copies, certificate
  organisation (certificate = show, course = season), certificate season order when a
  middle course is missing, manifest profile recording, offline metadata-only runs (network
  calls forbidden), course and module plots/tags/websites, certificate metadata
  parsing/order, and the CLI for both organisation modes.
- `SpecAuditTests` cover the `--verify-only --spec` path: mapping the certificate-root crawl
  cache to numbered child directories, per-course titles/counts, ignoring `resource/`, and
  writing no report for non-course directories.
- The full authenticated run used `validation_second_lesson/cookies.txt` (read-only) and
  wrote to `validation_coursera_completeness/full-run`; it did not modify the saved
  archive under `validation_second_lesson/out`.
- Plex, Jellyfin, Emby, and SKYBOX application playback was not tested.

## 2026-12-13 — google-data-analytics long-asset fixes

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform`
· Commit: `8b784ab`.

| Command | Result |
|---|---|
| `python -m unittest discover -s test -t . -p test_completeness.py -k ShortenedAssetTests -v` (before fix) | `FAILED (failures=1)`; `AssertionError: False is not true` |
| Same command after fix | `Ran 1 test in 0.061s`, `OK` |
| `python -m unittest discover -s test -t . -q` | `Ran 109 tests in 28.131s`, `OK (skipped=2)` |
| Backend suite with `uv run --isolated --no-project --python 3.12 --with sqlalchemy --with pydantic --with fastapi --with uvicorn --with httpx --with beautifulsoup4 --with lxml python -m unittest discover -s offline_platform/backend/tests -t offline_platform/backend -q` | `Ran 67 tests in 2.615s`, `OK` |
| Plain Python 3.14 backend suite | UNAVAILABLE: `ModuleNotFoundError: No module named 'sqlalchemy'` / `'pydantic'`; isolated dependency run used instead |
| `_rewrite_asset_references('C:/Coursera/Archive', 'google-data-analytics')` | `[assets] rewrote 13 HTML files for 75 shortened names` |
| Live `--verify-only --spec` audit of `google-data-analytics` | exit 0; 9 reports, all `complete=True`; totals `COMPLETE=618`, `ACCESS-RESTRICTED=192`, `UNSUPPORTED=18`, `PARTIAL=0`, `MISSING=0` |
| `python -m py_compile dl_coursera_run.py dl_coursera/completeness.py` | exit 0 |
| `git diff --check` | exit 0 |

### Coverage added

- `safe_component()` truncation and uniqueness, Windows long-path prefix and
  skip-existing behaviour in `DownloaderBuiltin`.
- Signed stale HTML reference repair via `.filename-map.json` expiry/HMAC suffix.
- Auditor recognition of mapped shortened filenames, including percent-encoded names.
- Both downloader failure shapes in `_report_download_failures()` are exercised by the
  live job-4 completion path; the crash was reproduced in job 2 before the fix.
