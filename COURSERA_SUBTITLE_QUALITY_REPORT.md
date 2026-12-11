# Coursera Reading Subtitle and MP4 Quality Report

Date: 2026-12-11
Repository: `dl_coursera` (branch `master`, base `035ec12`)
Status: `TEST VERIFIED` (unit suite) and locally verified against two real lesson
recordings. Not verified on a SKYBOX headset, and no full end-to-end course run was made.

## Category

Subtitle quality and MP4 playback packaging for narrated reading supplements
(`--generate-audio-subtitles`, `--generate-audio-mp4`).

## Reported symptoms

1. A word present in the reading text could disappear from the subtitles when forced
   alignment was not confident about it.
2. Cues were long and could span more than two display lines, with weak bottom margins.
3. The generated MP4 did not match the narration length, so audio ended before the video
   or vice versa, and sync drifted at the end.

## Evidence and root causes

### Lost words

WhisperX returns a per-word score. The previous pipeline discarded every word scoring below
`0.5` and then rebuilt cues from the survivors. In the first real lesson this removed the
acronym `AI` (score `0.427`), even though the narration clearly says it. Confidence was being
used as a text filter, which contradicts the requirement that every transcript word is
preserved.

### Long cues and line overflow

Cues were only capped by a character count and duration, without clause-aware splitting or a
line limit, so a single cue could run several lines and sit close to the frame edge.

### MP4 duration mismatch

`create_mp4` used a `color` source at `r=1` together with `-shortest`. The one-frame-per-second
source ends on a whole-second boundary, so `-shortest` truncated the audio: the second lesson
produced a `29.000 s` MP4 from a `29.376 s` narration. The audio stream was also re-encoded
instead of copied.

## Fix

`dl_coursera/reading_audio.py`

* Confidence now classifies whole sentences only (`_MIN_SENTENCE_SCORE = 0.5`). No word is
  ever removed because of its individual score.
* Sentence text is tokenized with real word timings; cues split at clause punctuation, then
  hard-split at word boundaries, bounded by `_MAX_CUE_CHARS = 84`,
  `_MAX_CUE_DURATION = 7.0`, and wrapped to at most two lines of `_CUE_WRAP_WIDTH = 42`.
* Text that a whole sentence cannot align is returned as `unresolved_sentences` instead of
  receiving a fabricated timestamp. `generate_subtitles` writes
  `<basename>.subtitle-report.json` with sentence counts, coverage, cue count, longest cue
  and unresolved text.
* `create_mp4` renders a `640x360` colour source at `_MP4_FRAME_RATE = 25` for
  `duration + 1.0 s` and relies on `-shortest`, so the container ends exactly on the audio
  boundary. MP3/AAC/ALAC audio is stream-copied; a failed copy retries with AAC.
* SRT and ASS both wrap to at most two lines. ASS margins are `60,60,40`.

`dl_coursera_run.py`

* `_postprocess_reading_audio` requests subtitle statistics, passes
  `output_base + '.subtitle-report.json'`, logs coverage and the longest cue, and logs each
  unresolved sentence instead of failing silently.

`README.md`, `DEVELOPMENT.md`

* Documented the all-words-preserved contract, the report file, two-line cues, and the
  exact-duration stream-copied MP4.

## Verification

### Unit tests

```
python -m unittest discover -s test -t .
Ran 32 tests in 4.682s
OK (skipped=2)
```

The two skips are environment-dependent and predate this change.

### Real lessons, library path

Regenerated with WhisperX in an isolated Python 3.12 environment
(`validation_second_lesson/verify_postprocess.py`):

| Lesson | Cues | Coverage | Unresolved | Longest cue |
| --- | --- | --- | --- | --- |
| course-overview | 69 | 1.000 | 0 | 6.00 s |
| about-this-optional-lesson | 8 | 1.000 | 0 | 6.34 s |

### Real lesson, CLI post-processing path

`validation_second_lesson/local_cli_check.py` calls the production
`dl_coursera_run._postprocess_reading_audio` with `generate_subtitle_files=True` and
`generate_mp4=True` on the saved `about-this-optional-lesson` manifest:

```
files [('.subtitle-report.json', 239), ('.srt', 733), ('.ass', 1449), ('.mp4', 614334)]
text_identical true
has_AI true
cues 8  max_ass_lines 2
mp3_duration 29.376  mp4_duration 29.376  delta 0.0
```

The log confirmed `alignment coverage 100.0% (74/74 words)`, `-c:a copy`, and
`-t 30.376 -i color=c=black:s=640x360:r=25`.

### Text preservation

Generated SRT compared with the reading text saved in each manifest:

| Lesson | Source words | SRT tokens | Whitespace-stripped text |
| --- | --- | --- | --- |
| course-overview | 591 | 590 | identical (3618 chars) |
| about-this-optional-lesson | 74 | 74 | identical (396 chars) |

The single token difference in the first lesson is punctuation spacing: the source has
`Certificate ,` and the subtitle has `Certificate,`. No word is missing, and `AI` is present
in both lessons.

### Cue timing

From `validation_second_lesson/cue_coverage.json` (cue start vs first spoken word):

| Lesson | Median word coverage | Min coverage | Median start delta | Max start delta |
| --- | --- | --- | --- | --- |
| course-overview | 1.0 | 0.6 | 0.085 s | 0.83 s |
| about-this-optional-lesson | 1.0 | 0.667 | 0.03 s | 0.17 s |

Cue transitions in `validation_second_lesson/sync_report.json` stay within about
`±0.18 s` of the nearest ASR word start.

### Video results

| Lesson | Narration | MP4 | Delta | Streams | Size |
| --- | --- | --- | --- | --- | --- |
| course-overview | 265.944 s | 265.944 s | 0.0 | h264 265.920 s + mp3 265.944 s | 5,546,064 B |
| about-this-optional-lesson | 29.376 s | 29.376 s | 0.0 | h264 29.360 s + mp3 29.376 s | 614,334 B |

Both containers hold only a video and an audio stream: subtitles are external and never
burned in. Rendered frames at begin/25/50/75/end under
`validation_second_lesson/render/<lesson>/` show at most two high-contrast lines inside the
safe area.

## Files changed

* `dl_coursera/reading_audio.py`
* `dl_coursera_run.py`
* `test/test_reading_audio.py`
* `test/test_reading_audio_postprocess.py`
* `README.md`
* `DEVELOPMENT.md`

## Remaining risk

* SKYBOX playback on a headset was not tested; the files are a conventional H.264/MP3 MP4
  plus external ASS/SRT.
* A complete course run (16 lectures) was not executed; post-processing was verified on two
  real lesson recordings and through the production CLI function on one of them.
* Alignment quality still depends on WhisperX; poor audio can leave a sentence unresolved.
  Such cases are now reported in `<basename>.subtitle-report.json` instead of producing
  wrong cues.
