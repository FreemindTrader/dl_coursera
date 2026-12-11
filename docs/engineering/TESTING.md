# Testing evidence: reading narration

Repository: `FreemindTrader/dl_coursera` · Branch: `master` · Base commit: `c4c60dd` · Date: 2026-12-11

## Environment

- Runtime/test Python: 3.14.6 on Windows.
- FFmpeg/FFprobe: 9.0.2 full build, on `PATH`.
- Optional alignment environment: isolated Python 3.12 venv at workspace `.venv-whisperx`,
  `whisperx==3.8.6`, NLTK `punkt_tab` downloaded into that venv.

## Commands and verbatim results

| Command | Result |
|---|---|
| `python -m compileall -q dl_coursera dl_coursera_run.py` | `compileall_exit=0` |
| `python -m unittest discover -s test -t . -v` | `Ran 28 tests` — `OK (skipped=2)` |
| `python dl_coursera_run.py --help` | exit 0; lists all six new CLI flags |
| `git diff --check` | `diff_check_exit=0` |
| `pip index versions whisperx` (Python 3.14) | `whisperx (3.2.0)`; newer versions excluded by Python bound |
| `pip install --dry-run whisperx==3.2.0` (Python 3.14) | failed: `ctranslate2==4.4.0` has no Python 3.14 wheel |
| `pip install whisperx==3.8.6` (Python 3.12 venv) | `Successfully installed ... whisperx-3.8.6` |
| `nltk.downloader punkt_tab` into venv data dir | exit 0; unzipped `tokenizers/punkt_tab.zip` |
| Real forced alignment of `audio.mp3` + `transcript.txt` | `segments 13`, first `0.06–4.32`, last `264.424–265.584`, max cue 221 chars, ~148 s CPU |
| FFprobe on generated `Course Overview.mp4` | duration `265.944000`; streams `[('video','h264'),('audio','aac')]`; `has_subtitle_stream False` |
| FFmpeg ASS render at t=2 s | exit 0; preview shows readable, wrapped, high-contrast bottom-centered text |

## Coverage notes

- 28 tests cover branch selection, signed-URL extension handling, audio task creation,
  HTML audio player, cache invalidation, CLI flags, WhisperX mapping with a fake module,
  confidence filtering, SRT/ASS writing and wrapping, and MP4 command construction.
- One MP4 test creates a real FFmpeg tone MP3, packages it, and verifies video+audio streams.
- Two authenticated API tests are skipped because `DL_COURSERA_COOKIES_BASE64` is unset.
- Full authenticated Coursera CLI integration was not run. The real integration subset used
  the previously downloaded narration and CML transcript from `live_investigation/poc/`.
