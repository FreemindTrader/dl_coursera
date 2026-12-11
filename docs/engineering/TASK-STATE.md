# Task state

Repository: `FreemindTrader/dl_coursera` · Branch: `master` · Base commit: `035ec12` · Updated: 2026-12-11

## Current objective

Fix reading-subtitle quality and MP4 duration: preserve every transcript word, use only real
word timings, report unresolved sentences instead of inventing cues, keep cues at one or two
lines, and make the MP4 duration equal the narration duration. Document the behaviour and
commit locally. No push is authorized.

## Completion state

`TEST VERIFIED`. The offline suite passes, both real lessons were regenerated, and the
production CLI post-processing path was run locally on one real lesson. A full authenticated
course run and SKYBOX headset playback are not verified.

## Completed

- Reading audio discovery via `fetchReadingAudio` and session `branchId`; original audio
  download with relative HTML audio player; CLI flags and cache invalidation.
- Subtitle pipeline keeps all transcript words. Confidence is evaluated per sentence
  (`_MIN_SENTENCE_SCORE = 0.5`); individual low-score words are never deleted.
- Cues split at clause punctuation then at word boundaries, capped at 84 characters and
  7 s, wrapped to at most two lines; SRT and ASS both enforce the two-line limit with a
  safe bottom margin.
- `generate_subtitles` writes `<basename>.subtitle-report.json` with coverage, cue count,
  longest cue and unresolved sentences; `_postprocess_reading_audio` logs those values.
- `create_mp4` uses a 25 fps `640x360` colour source lasting `duration + 1.0 s`, relies on
  `-shortest`, and stream-copies MP3/AAC/ALAC with an AAC fallback.
- README, DEVELOPMENT, KNOWN-ISSUES and `COURSERA_SUBTITLE_QUALITY_REPORT.md` updated.
- 32 unit tests pass: `Ran 32 tests / OK (skipped=2)`.
- Real lesson regeneration: `course-overview` 69 cues, coverage 1.000, unresolved 0,
  longest cue 6.00 s; `about-this-optional-lesson` 8 cues, coverage 1.000, unresolved 0,
  longest cue 6.34 s.
- SRT vs transcript: all words present; whitespace-stripped text identical (3618 and 396
  characters). The only token difference is `Certificate ,` normalised to `Certificate,`.
- MP4 durations exact: `265.944 / 265.944 s` (5,546,064 B) and `29.376 / 29.376 s`
  (614,334 B); video h264 + audio mp3, no subtitle stream.
- Local CLI integration (`local_cli_check.py` calling `_postprocess_reading_audio`):
  report/SRT/ASS/MP4 created, 8 cues, max 2 ASS lines, duration delta 0.0, `AI` present.
- Cue timing: median word coverage 1.0, median cue-start delta 0.085 s / 0.03 s, max 0.83 s
  / 0.17 s.

## In progress

- Local commit of the authorized code, test, documentation and report paths only.

## Next executable step

1. Commit only code/test/doc/knowledge/report paths with a descriptive message.
2. Report the commit hash in the completion message.
3. Do not push.

## Blocked decisions required from owner

- Provide a valid cookies file or set `DL_COURSERA_COOKIES_BASE64` for a full authenticated
  end-to-end Coursera run.
- Provide SKYBOX headset time for final visual playback verification.
