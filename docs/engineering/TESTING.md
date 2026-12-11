# Testing evidence: reading narration and media export

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/media-library-export` · Base commit: `aed415a` · Date: 2026-12-11

## Environment

- Runtime/test Python: 3.14.6 on Windows.
- FFmpeg/FFprobe: 9.0.2 full build, on `PATH`. MKVToolNix is not installed.
- Optional alignment environment: isolated Python 3.12 venv at workspace `.venv-whisperx`,
  `whisperx==3.8.6`, NLTK `punkt_tab` downloaded into that venv. The CLI runtime
  dependencies were installed into the same venv for the local integration check.

## Commands and verbatim results

| Command | Result |
|---|---|
| `python -m unittest discover -s test -t .` | `Ran 58 tests in 11.031s` — `OK (skipped=2)` |
| `python dl_coursera_run.py --help` | exit 0; lists all six audio flags and nine media-export flags |
| `python -m compileall -q dl_coursera dl_coursera_run.py` | exit 0 |
| `git diff --check` | exit 0; no whitespace errors |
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

## Coverage notes

- 58 tests cover branch selection, signed-URL extension handling, audio task creation,
  HTML audio player, cache invalidation, CLI flags, WhisperX mapping with a fake module,
  all-word preservation with sentence-level confidence, unresolved reporting, SRT/ASS
  writing and two-line wrapping, MP4 command construction and exact duration.
- Media-export tests cover metadata ordering, duplicate titles, safe names, byte-aware
  truncation, reserved names, subtitle language association, HTML dependency rewriting,
  skybox copy, Plex embedding, mkvmerge/FFmpeg commands, fallback, real language metadata,
  dry run, hardlink, incremental reuse, conflict preservation, explicit replace, export-only
  CLI without cookies, and rejection of outputs inside the archive.
- Two authenticated API tests are skipped because `DL_COURSERA_COOKIES_BASE64` is unset.
- Full authenticated Coursera download integration was not run. Real export tests used the
  saved narration and CML transcripts under `validation_second_lesson/`.
- Plex, Jellyfin, Emby, and SKYBOX application playback was not tested.
