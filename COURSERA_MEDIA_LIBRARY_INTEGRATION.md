# Coursera Media Library Integration

Date: 2026-12-11
Repository: `FreemindTrader/dl_coursera`
Branch: `feature/media-library-export`
Commit: `b7aa20a` (implementation, tests, documentation)
Status: `TEST VERIFIED` — 58 unit tests pass and all three profiles were exercised on the
saved real course with the source archive proven unchanged. No push, pull request, or
Plex/Jellyfin/SKYBOX application playback was performed.

## External importer reviewed

Reference: <https://github.com/Joonas12334/coursera-dl-plex-importer> (HEAD `57fbc6c`),
plus upstream issue <https://github.com/FLZ101/dl_coursera/issues/28>.

Documented behaviour studied: course-folder parsing, module→season and item→episode
mapping, `SxxExx - Title` names, MKVToolNix-first subtitle muxing with FFmpeg fallback,
asset isolation, middle truncation measured in bytes against the 255-byte component and
260-character Windows path limits, and a tree/dry-run preview.

No source code was copied. The reference repository has no `LICENSE` file, no license
declaration in its README, and no license metadata in the checkout; redistribution is
therefore not granted. This implementation is independent and uses the documented
behaviour only as a functional reference. Course titles and ordering come from
`dl_coursera`'s own `.cache/crawl.json`; names are generated from that metadata rather than
mimicking the reference's title-casing.

## Architecture implemented

`dl_coursera/media_export/` is a separate, read-only consumer of a completed download. The
archive remains the authoritative copy; the exporter writes only under `--media-output`.
An output directory inside the source is rejected before any write.

| Module | Responsibility |
| --- | --- |
| `metadata.py` | Parse `.cache/crawl.json`; map `NN@` directories to module/lesson/item titles and order; expand specializations by prefix |
| `naming.py` | Windows/SMB-safe components, reserved names, trailing dots, byte-aware middle truncation, deterministic collision suffixes, long-path prefix |
| `subtitles.py` | Same-stem SRT/ASS/VTT association, language-suffix parsing, ISO 639-2 mux codes |
| `assets.py` | Per-episode asset copies, shared `resource/` tree, local HTML reference rewriting, dependency preservation |
| `muxer.py` | `mkvmerge` preferred, FFmpeg fallback, stream copy only, atomic output, no burn-in |
| `validator.py` | FFprobe duration/stream checks and embedded-language inspection |
| `manifest.py` | Source fingerprints, `media-library.json`, incremental index, atomic write |
| `organizer.py` | Scan, plan, conflict handling, hardlinks, execution, show/season/episode assignment |
| `cli.py` | `--media-*` arguments, export-only source discovery, human report |
| `profiles.py` | `skybox`, `plex`, `jellyfin` container/embed defaults |

Mapping: one course = one show, one module = one season, one playable item = one episode.
`--media-season-mode course` collapses the course into one season. Titles and order come
from crawl metadata; when it is absent, numeric `NN@` prefixes and deterministic natural
directory order are used, and the fallback is recorded in the user-facing documentation.

SKYBOX keeps the source container (MP4/MKV) and writes external ASS/SRT. Audio-only lessons
reuse the MP4 produced by the existing `reading_audio.create_mp4()` pipeline. Plex and
Jellyfin embed subtitles into MKV by default and retain the original video/audio streams.
A lesson without subtitles keeps its original container instead of being converted for no
reason.

## Files added

* `dl_coursera/media_export/__init__.py`
* `dl_coursera/media_export/metadata.py`
* `dl_coursera/media_export/naming.py`
* `dl_coursera/media_export/subtitles.py`
* `dl_coursera/media_export/assets.py`
* `dl_coursera/media_export/muxer.py`
* `dl_coursera/media_export/validator.py`
* `dl_coursera/media_export/manifest.py`
* `dl_coursera/media_export/organizer.py`
* `dl_coursera/media_export/cli.py`
* `dl_coursera/media_export/profiles.py`
* `test/test_media_naming.py`
* `test/test_media_muxer.py`
* `test/test_media_export.py`
* `test/test_media_cli.py`

## Files modified

* `dl_coursera_run.py` — media arguments, export-only path before login, post-download
  export, optional `--cookies`/`slug` outside export-only.
* `README.md`, `DEVELOPMENT.md` — profiles, commands, layout, assets, incremental behavior,
  dependencies, attribution and limitations.
* `docs/engineering/ARCHITECTURE.md`, `DECISIONS.md`, `KNOWN-ISSUES.md`, `TESTING.md`,
  `TASK-STATE.md` — current contracts, decisions, evidence and remaining limits.

## CLI options

```
--export-media-library       export after a normal download
--media-export-only          export existing downloads without authentication
--media-source PATH          course directory (optional)
--media-profile {skybox,plex,jellyfin}
--media-output PATH          library root (default <outdir>/Coursera-Media)
--media-dry-run              plan only, no writes
--media-copy-mode {copy,hardlink}
--media-embed-subtitles      force embedding
--media-season-mode {module,course}
--media-replace              overwrite differing destinations explicitly
```

Export-only mode never calls login or the Coursera API. With `--outdir` and no slug it
scans every course directory; the media output directory is skipped.

## SKYBOX export results

Input: `validation_second_lesson/out/develop-generative-ai-applications-get-started`
(2 narrated lessons with real MP4/ASS/SRT, 3 modules in metadata, 1 module with media).

```
Season 01/S01E01 - Course Overview.mp4         265.944 s  h264 + mp3
Season 01/S01E01 - Course Overview.ass
Season 01/S01E01 - Course Overview.srt
Season 01/S01E02 - About this Optional Lesson.mp4  29.376 s
Season 01/S01E02 - About this Optional Lesson.ass/.srt
Assets/S01E01 - Course Overview/...             HTML + MP3 + report
Assets/_resources/resource/...                 75 shared dependency files
media-library.json                              2 entries
```

Verified: audio present, no subtitle stream inside MP4 (nothing burned in), external names
match the media basename, durations equal the source MP3, exported SRT and ASS are
byte-identical to the generated files, and all three local HTML references resolve
(`checked=3, missing=[]`). A second run reported `0 new, 2 reused, 0 asset(s)` and both
entries were `unchanged`.

## Plex export results

Two MKV files; each contains `h264` video, `mp3` audio, `ass` subtitle, and `subrip`
subtitle. Durations are `265.944` and `29.376 s`. Streams were copied, not re-encoded.
The embedded SRT track's first cue (`00:00:00,060 --> 00:00:04,320`) matches the source.
Assets were exported under the same show layout.

`mkvmerge` is not installed in this environment, so the real mux used the FFmpeg fallback.
The MKVToolNix command and preference path are covered by unit tests; a real `mkvmerge`
run remains environment-blocked.

## Jellyfin export results

Jellyfin shares the Plex logic and produced the same result: two MKV files with
`h264`/`mp3`/`ass`/`subrip`, matching durations, embedded subtitles, and exported assets.
The manifest records `profile: jellyfin`.

## Subtitle muxing results

* External ASS/SRT are never burned in; the muxer has no subtitles video filter.
* FFmpeg command maps the media plus every subtitle, uses `-c copy`, sets language/title
  metadata, marks the first track default, and writes Matroska atomically.
* A real FFmpeg test with an `en` subtitle reports language `eng` in the MKV.
* Subtitles without a language suffix are embedded as `und`; guessing would fabricate
  metadata.
* Existing MKV files with the expected languages are copied instead of remuxed.

## Regression and test results

```
python -m unittest discover -s test -t .
Ran 58 tests in 10.723s
OK (skipped=2)
```

The two skips are the authenticated API tests that require `DL_COURSERA_COOKIES_BASE64`.
Reading narration, subtitle preservation, two-line cues, exact-duration MP4, CLI flags,
cache invalidation, and existing download tasks remain covered by the original tests.

Real validation evidence: `validation_media_export/real_validation.json` plus the three
profile trees under `validation_media_export/final/`. The source snapshot (105 files) was
identical before and after all exports.

## Known limitations

* Plex, Jellyfin, Emby, and SKYBOX application playback and library scans were not run.
* `mkvmerge` is unavailable here; only the FFmpeg fallback was proven with real media.
* Generated reading subtitles have no language code and are embedded as `und`.
* Cross-page HTML links are logged and skipped; direct media/CSS/JS dependencies are
  preserved.
* Pre-existing assets are kept unless `--media-replace` is given and are not represented
  by a per-asset conflict entry.
* Specialization expansion uses numeric prefixes or slug fragments; unusual layouts fall
  back to treating the root as one course.
* A full authenticated download followed by export was not run; export used saved real
  course data.

## Git

* Branch: `feature/media-library-export`
* Implementation commit: `b7aa20a`
* Base: `aed415a` (subtitle/MP4 fix)
* Local only; no push and no pull request.

## Upstream contribution readiness

The exporter is isolated in its own package, imports optional tools lazily, leaves the
crawler/downloader untouched, preserves existing CLI behavior when no `--media-*` flag is
used, and has focused tests plus real-media evidence. It can be reviewed independently of
the narration changes. Remaining work before an upstream pull request: a maintainer
decision on the license attribution wording, a CI run on Linux/macOS, a real `mkvmerge`
run, and confirmation of the desired season/episode convention.
