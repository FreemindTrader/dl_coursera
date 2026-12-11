# Coursera Second Audio Lesson Validation

Independent operational validation by WorkBuddy. No product source code was modified.

- Date: 2026-12-11
- Repository: `c:/Users/tonyfreemind.SERVER2025/CodeBuddy/20261210073835-dppeqcaj/dl_coursera`
- Branch / commit tested: `master` @ `035ec12` (`Add reading narration download and SKYBOX playback support`)
- Working tree during test: clean apart from three untracked sample media files created by the earlier investigation
- Isolated test root: `c:/Users/tonyfreemind.SERVER2025/CodeBuddy/20261210073835-dppeqcaj/validation_second_lesson`
- Production download directories: not touched

## 1. Verdict

| Area | Result |
| --- | --- |
| Compatibility of the new audio feature with a second reading lesson | **PASS** |
| Reading HTML + offline player | **PASS** |
| Narration audio download | **PASS** |
| MP4 packaging | **FAIL (minor)** — container 0.376 s shorter than source |
| ASS/SRT generation | **PASS** (files valid) |
| Subtitle text fidelity | **FAIL (minor)** — the word "AI" is dropped from cue 1 |
| Subtitle synchronization at 0 / 25 / 50 / 75 / end | **PASS for cue boundaries**, **WEAK inside one 14.8 s cue** |
| SKYBOX headset playback | **NOT TESTED** — no headset available |

Overall: the feature works on the second lesson and is not lesson-specific. Two reproducible defects
remain (MP4 duration truncation, dropped low-confidence word), plus one readability limitation
(over-long merged cue). Nothing here blocks Freeman's SKYBOX smoke test.

## 2. Second lesson identification

| Field | Value |
| --- | --- |
| Lesson | About this Optional Lesson |
| URL | `https://www.coursera.org/learn/develop-generative-ai-applications-get-started/supplement/GrKlw/about-this-optional-lesson` |
| Course slug | `develop-generative-ai-applications-get-started` |
| Course ID | `1Ek76wAuEfCm2BKpUCEabw` |
| Item ID | `GrKlw` |
| Item slug | `about-this-optional-lesson` |
| `contentSummary.typeName` | `supplement` |
| `definition.assetTypeName` | `cml` |
| Branch ID used | `branch~Yh46JsugEfGf_RL_5W_m-Q` |

## 3. API compatibility with the first lesson

| Aspect | Course Overview (`bu2ip`) | About this Optional Lesson (`GrKlw`) | Compatible |
| --- | --- | --- | --- |
| Item type | `supplement` / `cml` | `supplement` / `cml` | Yes |
| Audio discovery | GraphQL `lowStakesLearning.readingAudio` | Same query, HTTP 200 | Yes |
| Operation posting | `/graphql-gateway?opname=fetchReadingAudio`, batch array payload | Identical | Yes |
| Audio delivery | presigned S3 URL | presigned S3 URL, same host | Yes |
| Audio host | `audio-narration-for-readings.s3.amazonaws.com` | same | Yes |
| Audio object path | `/audio/atoms/<atom>@<n>/en.mp3` | `/audio/atoms/yET9gxbtEfCjow7uJEvFxw%404/en.mp3` | Yes |
| URL signature | `X-Amz-*` query, `X-Amz-Expires=21600` | Same (6-hour validity) | Yes |
| Transcript source | CML text, no timing | CML text, no timing | Yes |
| Native subtitle timing | absent | absent | Yes (same limitation) |

Notes:

- The S3 object name is an atom ID, not the item ID. The downloader never relies on that
  correspondence, so this difference is harmless.
- A supplement without narration is handled gracefully: during the course crawl the tool logged
  `[crawl_supplement] no reading audio for xf5WZ` and continued.
- Audio is served with `en.mp3` as the final path segment, so the downloader's extension detection
  produced `.mp3`. No signed-query suffix leaked into the file name.

## 4. How the test was executed

The documented CLI options were verified present:

```text
--download-reading-audio
--generate-audio-subtitles
--generate-audio-mp4
--alignment-device {auto,cpu,cuda}
--alignment-language ALIGNMENT_LANGUAGE
--alignment-model ALIGNMENT_MODEL
```

A literal `dl_coursera_run.py <slug>` run with all three flags would also download 16 video lectures
(several GB). To keep the test isolated and focused on the second lesson, the driver called the same
production functions the CLI calls, in this order:

```text
dl_coursera_run.crawl(cookies, slug, outdir, spec=False, quiz=False, download_reading_audio=True)
dl_coursera_run.gather_dl_tasks(outdir, soc, subtitles=None, download_reading_audio=True, return_manifest=True)
dl_coursera_run.download(<tasks filtered to the target lesson>)
dl_coursera.reading_audio.generate_subtitles(audio, text, output_base, language='en', device='auto')
dl_coursera.reading_audio.create_mp4(audio, output_base + '.mp4')
```

This is a deviation from a single literal CLI invocation and is disclosed here. Argument parsing and
cache invalidation for the new flags are covered by the repository's own unit tests.

Commands actually executed:

```bash
# 1. Documented CLI surface
python dl_coursera_run.py --help

# 2. Course crawl + targeted download, isolated output directory
python validation_second_lesson/run_lesson.py course-overview
python validation_second_lesson/run_second_lesson.py

# 3. Optional post-processing (WhisperX + FFmpeg) in the isolated Python 3.12 venv
NLTK_DATA=<venv>/nltk_data <venv>/Scripts/python.exe validation_second_lesson/postprocess_lesson.py course-overview
NLTK_DATA=<venv>/nltk_data <venv>/Scripts/python.exe validation_second_lesson/postprocess_second_lesson.py
```

Authentication: cookies were exported from the already-authenticated Edge session over CDP into a
local Netscape cookie file inside the isolated test root. No cookie value is printed, stored in the
report, or committed.

## 5. Downloaded output inventory

Second lesson, under
`out/develop-generative-ai-applications-get-started/01@foundations-of-generative-ai-and-prompt-/02@optional-generative-ai-essentials/01@about-this-optional-lesson/`:

| File | Size |
| --- | --- |
| `01@about-this-optional-lesson.html` | 2,904 B |
| `01@about-this-optional-lesson.mp3` | 587,520 B |
| `01@about-this-optional-lesson.mp4` | 351,621 B |
| `01@about-this-optional-lesson.srt` | 631 B |
| `01@about-this-optional-lesson.ass` | 1,295 B |

First lesson, re-generated through the identical pipeline for a fair comparison:

| File | Size |
| --- | --- |
| `01@course-overview.html` | 7,140 B |
| `01@course-overview.mp3` | 5,318,880 B |
| `01@course-overview.mp4` | 3,307,123 B |
| `01@course-overview.srt` | 5,204 B |
| `01@course-overview.ass` | 6,321 B |

The freshly downloaded first-lesson MP3 is byte-identical to the earlier investigation audio
(5,318,880 B, same SHA-256), so the pipeline is continuous with prior work.

## 6. HTML verification

Loaded over `http://127.0.0.1:8765` from the real output tree (a local server, so relative
`resource/` paths resolve exactly as they do for a user opening the file from disk).

| Check | Result |
| --- | --- |
| HTML exists and title correct | PASS — `About this Optional Lesson` |
| Reading body preserved | PASS — one paragraph plus a 3-item ordered list |
| Links preserved | PASS — 3 links, identical to the live lesson |
| Heading structure | PASS (expected 0 headings) — the source CML has no headings; the 3 headings on the live page belong to Coursera chrome |
| Paragraph / list / link counts vs live | 4 / 3 / 3 offline vs 4 / 3 / 3 live |
| Audio player present | PASS — `<audio controls preload="metadata">` |
| Player references local file | PASS — `src="01@about-this-optional-lesson.mp3"` |
| Offline opening | PASS — 0 external (non-localhost) requests; every page asset returned 200. The only 404 was the browser's automatic `/favicon.ico` request, which is not referenced by the page |
| Offline playback | PASS — muted `play()` advanced `currentTime` to 1.47 s |
| Audio duration in page | 29.376 s, `readyState 4` |

The live page's leading UI text ("About this Optional Lesson", "Loading audio…") is absent from the
download, as intended. All reading text is a verbatim subset of the live page text.

## 7. Audio verification

`ffprobe` on the downloaded narration:

| Field | Value |
| --- | --- |
| Container / codec | MP3 / `mp3` |
| Sample rate | 24,000 Hz |
| Channels | mono |
| Bit rate | 160,000 bps |
| Duration | 29.376 s |
| Size | 587,520 B |

Online lesson: the live page's own audio element reports `29.376 s` — exact match.
First lesson for comparison: 265.944 s, 24 kHz mono 160 kbps. Same encoding profile.

No truncation, no zero-length file, no HTML error page saved as media.

## 8. MP4 verification

| Check | Second lesson | First lesson |
| --- | --- | --- |
| Video stream | H.264, 640x360 | H.264, 640x360 |
| Audio stream | AAC, 24 kHz | AAC, 24 kHz |
| Container duration | **29.000 s** | 265.944 s |
| Audio stream duration | **28.971 s** | 265.944 s |
| Source MP3 duration | 29.376 s | 265.944 s |
| Burned-in subtitles | none (no subtitle stream) | none |
| Plays in browser | PASS, `readyState 4` | PASS |
| Size | 351,621 B (~12 KB/s) | 3,307,123 B |

MP4 audio was decoded and independently transcribed: the narration is complete through
"Generative AI foundation models and platforms." ending at 28.66 s, inside the 28.971 s stream.
So no spoken content is lost; only ~0.4 s of trailing silence is trimmed.

### Defect 1 — MP4 container shorter than the source audio

- Expected: MP4 duration equals the narration duration (29.376 s), as it does for the first lesson.
- Actual: 29.000 s container, 28.971 s audio.
- Cause: `create_mp4()` builds the video from `color=...:r=1` (1 fps) limited by `-t 29.376` and
  applies `-shortest`. At 1 fps the last partial second is dropped (29 whole frames), so the muxer
  ends at 29.0 s. The first lesson escaped truncation because its audio stream finished after the
  video stream; the short lesson does not.
- Impact: tail silence only; no words lost. Still violates an exact-duration expectation and would
  clip anything timed after 29.0 s.
- Reproduction:

```bash
ffprobe -v error -show_entries format=duration:stream=codec_type,duration \
  -of json "01@about-this-optional-lesson.mp4"
# format 29.000000, video 29.000000, audio 28.970667 (source MP3 29.376)
```

## 9. ASS / SRT verification

Both files exist. Both decode as UTF-8.

| Check | Result |
| --- | --- |
| SRT cue count | 5 |
| ASS `Dialogue` events | 5 |
| Cue order | monotonically increasing |
| Cue bounds | within narration duration; last cue ends 28.776 s < 29.376 s |
| ASS structure | `[Script Info]`, `[V4+ Styles]`, `[Events]` present, `PlayResX/Y 1280x720` |
| ASS line wrapping | `\N` soft breaks present; 4 lines for the long cue |
| Rendered frames | readable, wrapped, high contrast, bottom-aligned, no clipping |

Generated cues (SRT):

```text
1  00:00:00,040 --> 00:00:02,541  This short lesson introduces the basics of Generative
2  00:00:03,222 --> 00:00:06,804  that are required as background for this and other courses in the program.
3  00:00:07,464 --> 00:00:12,007  If you are already familiar with GenAI fundamentals feel free to skip ahead to the next lesson.
4  00:00:12,847 --> 00:00:27,655  Or, if you require a more in depth training in GenAI we encourage you to complete the following courses: Generative AI: Introduction and Applications Generative AI: Prompt Engineering Essentials Generative AI: Foundation
5  00:00:27,715 --> 00:00:28,776  Models and Platforms
```

### Defect 2 — dropped low-confidence word

- Expected: cue text matches the narration; a short word is retimed, not deleted.
- Actual: cue 1 reads "basics of Generative" and the spoken "AI" is missing.
- Evidence: WhisperX aligned `AI` at 2.641 s with confidence `0.427`, below the module's
  `_MIN_WORD_SCORE = 0.5`, so it was omitted. Independent Whisper `tiny.en` hears
  "basics of generative AI" at 2.58–3.10 s. Token diff between reading text and subtitle text:
  transcript 74 tokens, subtitles 73, missing `ai`.
- Impact: meaning-changing omission ("Generative" vs "Generative AI"). The same mechanism also drops
  tokens on the first lesson (`as`, `of`, `1`, `3`, `3`), so the behaviour is systemic, not specific
  to this lesson.
- Reproduction: regenerate subtitles for this lesson; the cue ends at 2.541 s while the next cue
  starts at 3.222 s, leaving the audio word "AI" with no cue.

### Limitation 3 — over-long merged cue

Cue 4 covers 12.847–27.655 s (14.81 s) and merges four separately spoken sentences, because the
source text lists three course names without sentence punctuation. Boundaries are accurate, but the
whole list is displayed while the narration is still at "in-depth training". Maximum cue length for
the first lesson is similar (15.46 s, mean 8.43 s), so this is a general segmentation limit rather
than a second-lesson failure.

## 10. Synchronization results

Independent ASR (`faster_whisper` `tiny.en`, word timestamps) was run on the downloaded MP3, not on
the aligned output, so the comparison is not circular.

| Checkpoint | Time | Cue on screen | ASR words at that time | Verdict |
| --- | --- | --- | --- | --- |
| Beginning | 1.0 s | cue 1 "This short lesson introduces the basics of Generative" | "introduces" (0.88–1.34) | PASS |
| ~25% | 7.8 s | cue 3 "If you are already familiar with GenAI fundamentals…" | "already" (8.00–8.24) | PASS |
| ~50% | 14.688 s | cue 4 (all three course names) | "more in-depth training in Gen AI" (14.12–15.78) | WEAK — text ahead of audio |
| ~75% | 22.032 s | cue 4 (unchanged) | "Generative AI prompt engineering…" (22.96–25.20) | WEAK — same long cue |
| Near end | 28.0 s | cue 5 "Models and Platforms" | "and platforms" (28.08–28.32) | PASS |

Cue-boundary accuracy versus ASR sentence boundaries:

| Cue | Cue span | Nearest ASR span | Delta |
| --- | --- | --- | --- |
| 1 | 0.040–2.541 | 0.00–2.58 (word "generative") | +0.04 / −0.04, then "AI" 2.58–3.10 is uncovered |
| 2 | 3.222–6.804 | 3.10–6.90 | +0.12 / −0.10 |
| 3 | 7.464–12.007 | 7.46–12.22 | 0.00 / −0.21 |
| 4 | 12.847–27.655 | 12.68–27.64 (four ASR sentences) | +0.17 / +0.02 |
| 5 | 27.715–28.776 | 27.64–28.70 | +0.08 / +0.08 |

Rendered frames at the five checkpoints are stored as `render/begin.png`, `q25.png`, `q50.png`,
`q75.png`, `end.png`. All show visible, wrapped, unclipped subtitles.

## 11. SKYBOX compatibility

Actual generated basenames:

```text
01@about-this-optional-lesson.mp4
01@about-this-optional-lesson.ass
01@about-this-optional-lesson.srt
```

- MP4 / ASS / SRT share an identical basename, satisfying the sidecar-matching requirement.
- The basename uses the Coursera item slug, not the display title. The brief's example
  (`About this Optional Lesson.mp4/.ass/.srt`) does not match the implementation; matching between
  the three files still holds, which is what SKYBOX needs.
- MP4 is ordinary 2D H.264 + AAC, 640x360, no subtitle stream, suitable for 2D playback.
- Headset playback was **not** verified. Files are ready for Freeman's SKYBOX test.
- Files live in the isolated test directory, not on any headset-accessible storage.

## 12. Comparison with the first lesson

Both lessons were regenerated through the same code path and the same ffprobe/ASR checks.

| Test | Course Overview | About this Optional Lesson |
| --- | --- | --- |
| Reading HTML | PASS (7,140 B, 30 cues source text) | PASS (2,904 B) |
| Audio discovery | PASS (`readingAudio` GraphQL) | PASS (same query) |
| Audio download | PASS, 5,318,880 B | PASS, 587,520 B |
| Audio format | MP3 24 kHz mono 160 kbps | identical |
| Online duration match | 265.944 s | 29.376 s, matches live page |
| Offline HTML player | PASS | PASS, plays offline |
| MP4 generation | PASS, 265.944 s | PASS but 29.000 s (truncated) |
| MP4 streams | H.264 640x360 + AAC | identical |
| Subtitle burn-in | none | none |
| ASS subtitles | PASS, 30 cues | PASS, 5 cues |
| SRT subtitles | PASS, 30 cues | PASS, 5 cues |
| Cue ordering / bounds | PASS | PASS |
| Subtitle text fidelity | drops `as`, `of`, `1`, `3`, `3` | drops `ai` |
| Subtitle synchronization | boundaries verified previously | boundaries ±0.12 s; one 14.8 s cue runs ahead |
| Offline playback | PASS | PASS |

No lesson-specific incompatibility was found: type, delivery, signing, and content structure are the
same. The two defects reproduce independently of which lesson is processed.

## 13. Files preserved

Test root `validation_second_lesson/`:

- `run_second_lesson.py`, `run_lesson.py`, `postprocess_second_lesson.py`, `postprocess_lesson.py`
  — drivers used (no repository import changes)
- `manifest.json`, `manifest_course-overview.json` — audio manifest entries with reading text
- `lesson_evidence.json`, `media_evidence.json` — sanitized metadata and media/subtitle metrics
- `asr_words.json` — independent ASR word timings
- `render/*.png` — subtitle frames at the five checkpoints
- `out/...` — downloaded HTML/MP3/MP4/SRT/ASS for both lessons

Authentication material stays in `cookies.txt` inside the test root; it is not reproduced in this
report and was not committed.

## 14. Reproduction summary for CodeBuddy

Two issues, both independent of lesson identity:

1. `reading_audio.create_mp4()` — 1 fps color source plus `-shortest` yields a container shorter
   than the audio for short narrations (`29.000` vs `29.376`). Consider a higher frame rate or
   `-t` on the output, or drop `-shortest`.
2. `reading_audio` word filtering — words scoring below `0.5` are deleted from cues instead of being
   merged into a neighbouring timed word, producing "basics of Generative" for a text that says
   "basics of Generative AI". Affects both lessons.

Readability (non-blocking): cues can reach ~15 s and 4 lines because list-style text has no sentence
punctuation; consider a maximum cue duration with proportional splitting.

No files in `dl_coursera` were modified during this validation; `master` remains at `035ec12`,
ahead of `origin/master` by one commit.
