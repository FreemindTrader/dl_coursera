# Testing evidence: reading narration

Repository: `FreemindTrader/dl_coursera` · Branch: `master` · Base commit: `035ec12` · Date: 2026-12-11

## Environment

- Runtime/test Python: 3.14.6 on Windows.
- FFmpeg/FFprobe: 9.0.2 full build, on `PATH`.
- Optional alignment environment: isolated Python 3.12 venv at workspace `.venv-whisperx`,
  `whisperx==3.8.6`, NLTK `punkt_tab` downloaded into that venv. The CLI runtime
  dependencies were installed into the same venv for the local integration check.

## Commands and verbatim results

| Command | Result |
|---|---|
| `python -m unittest discover -s test -t .` | `Ran 32 tests in 4.682s` — `OK (skipped=2)` |
| `python dl_coursera_run.py --help` | exit 0; lists all six reading-audio CLI flags |
| `git diff --check` | exit 0; no whitespace errors |
| `validation_second_lesson/verify_postprocess.py` (WhisperX venv) | `course-overview cues=69 coverage=1.000 unresolved=0 max_cue=6.00`; `about-this-optional-lesson cues=8 coverage=1.000 unresolved=0 max_cue=6.34` |
| `validation_second_lesson/local_cli_check.py` | production `_postprocess_reading_audio`; report/SRT/ASS/MP4 created, 8 cues, 2 max ASS lines, `text_identical true`, `has_AI true` |
| FFprobe `course-overview.mp3` / `.mp4` | `265.944 / 265.944 s`, delta 0.0; h264 `265.920` + mp3 `265.944`; 5,546,064 B |
| FFprobe `about-this-optional-lesson.mp3` / `.mp4` | `29.376 / 29.376 s`, delta 0.0; h264 `29.360` + mp3 `29.376`; 614,334 B |
| SRT vs manifest transcript | lesson 1: 591 source words, all present after normalising `Certificate ,` to `Certificate,`; whitespace-stripped text identical. Lesson 2: 74/74 identical |
| `validation_second_lesson/cue_coverage.json` | median word coverage 1.0 (min 0.6 / 0.667); median cue-start delta 0.085 s / 0.03 s; max 0.83 s / 0.17 s |
| FFmpeg ASS render at begin/25/50/75/end | frames in `validation_second_lesson/render/<lesson>/`; at most two high-contrast lines inside the safe area |

## Coverage notes

- 32 tests cover branch selection, signed-URL extension handling, audio task creation,
  HTML audio player, cache invalidation, CLI flags, WhisperX mapping with a fake module,
  all-word preservation with sentence-level confidence, unresolved reporting, SRT/ASS
  writing and two-line wrapping, and MP4 command construction.
- One MP4 test creates a real FFmpeg tone MP3, packages it, and verifies video+audio streams
  and that the command stream-copies compatible audio.
- Two authenticated API tests are skipped because `DL_COURSERA_COOKIES_BASE64` is unset.
- Full authenticated Coursera CLI integration was not run. The real integration subset used
  saved narration and CML transcripts under `validation_second_lesson/`.
