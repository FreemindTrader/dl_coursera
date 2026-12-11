# Coursera Native Audio-to-Text Synchronization Investigation

Date: 2026-12-11
Repository: `FreemindTrader/dl_coursera` (local `dl_coursera/`, `master` @ `035ec12`)
Scope: live authenticated browser + API + client-bundle inspection. No product code was modified,
no commit was made, no credentials or signed URLs are reproduced.

## 1. Answer

**Coursera does not provide native synchronization data for reading-narration lessons.** Its reading
audio service returns a single field, `audioUrl`, and the reading viewer renders static CML text with
no timing attributes. During real playback, the reading container produced **zero DOM mutations**,
**no highlight styling**, and **no scrolling** on both target lessons.

Consequently:

- Native timing cannot generate SRT/ASS for these lessons.
- WhisperX (or another aligner) **cannot be eliminated** with the data Coursera exposes today.
- No source change is justified by this investigation.

The highlighting Freeman observed is real in some context, but it is **not produced by the Coursera
reading page**. Section 8 lists the two mechanisms that do highlight text and how to distinguish them
in under a minute.

## 2. Lessons inspected

| Field | Course Overview | About this Optional Lesson |
| --- | --- | --- |
| Item ID / slug | `bu2ip` / `course-overview` | `GrKlw` / `about-this-optional-lesson` |
| Type | `supplement`, asset `cml` | `supplement`, asset `cml` |
| Course ID | `1Ek76wAuEfCm2BKpUCEabw` | same |
| Branch | `branch~Yh46JsugEfGf_RL_5W_m-Q` | same |
| Duration | 265.944 s | 29.376 s |
| Highlight during playback | none | none |

Session: the pre-existing authenticated Microsoft Edge CDP endpoint on `127.0.0.1:9222`, same
profile used for the two earlier investigations. Playback was started by clicking the page's own
`button[aria-label="Play"]`, not by calling `audio.play()`.

## 3. Observed playback behavior

A `MutationObserver` was attached to `[data-testid="cml-viewer"]` with
`attributes`, `attributeOldValue`, `childList`, and `characterData` before playback, then the player
was started and sampled once per second.

| Observation | Course Overview (24 s) | About this Optional Lesson (12 s) |
| --- | --- | --- |
| Audio advanced | 0 → 24.04 s, not paused | 0 → 11.94 s, not paused |
| DOM mutations in reading container | **0** | **0** |
| Elements with non-transparent background | **0** | **0** |
| Window scroll (`scrollY`) | 0 throughout | 0 throughout |
| Container scroll (`scrollTop`) | 0 throughout | 0 throughout |
| `CSS.highlights` registry | empty | empty |
| Click on a paragraph seeks audio | not tested | **no** (11.94 → 13.48 s over 1.5 s = normal playback) |
| Text selection after click | not tested | empty |

Structural checks on reset:

- `[data-testid="cml-viewer"]` children are plain `p`, `h2`, `ul` elements; no `data-start`,
  `data-end`, `data-time`, `data-active`, or `data-cue` attributes anywhere.
- No transcript button (`button[aria-label="Transcript"]`) exists on either reading page.
- No `<track>` elements, no `audio.textTracks`, no iframes, no shadow roots.
- The only `data-testid` in the player is `audio-player` / `audio-element`; controls are Play,
  Playback rate, Mute, Settings.

## 4. Client code path

Bundles served to this account: `en.61.15145a6f314b1fb410a7.js` and peers from
`d3njjcbhbojbot.cloudfront.net/webapps/r2-builds/br/ondemand/`.

`components_ReadingNarrationPlayer` accepts exactly:

```text
audioUrl, courseId, branchId, itemId, onComplete, onEnd, onSeek, className
```

It renders the shared `AudioNarrationPlayer` with `autoPlay`, `showAutoplayToggle`, and tracking
callbacks. There is **no transcript, timing, cue, or highlight prop**. `onSeek` only resets the
completion state and emits tracking; it does not map audio time to text.

`components_ReadingAudioContainer` performs one GraphQL query (`fetchReadingAudio`), reads
`lowStakesLearning.readingAudio.audioUrl`, and either renders the player or a “Listen to reading”
banner. Nothing else consumes the audio time.

Token search across all loaded bundles:

| Token | Hits |
| --- | --- |
| `karaoke`, `readAlong`, `read_along`, `readingHighlight`, `wordHighlight`, `sentenceHighlight`, `activeParagraph`, `activeWord` | 0 |
| `transcript` in `en.61` (reading player chunk) | 0 |
| `textTrack`, `cue` | only in `en.app` (video captions) |

The `highlight` hits in `en.61` belong to a text-selection popover
(`useTextHighlightPopoverTracking`, `reading_ai_summary_interaction`, value `highlighted`) triggered
by user text selection, not by playback.

## 5. API evidence

### 5.1 Only one field exists

`fetchReadingAudio` returns type `LowStakesLearning_ReadingAudio`. A field-probe request asked for
`audioUrl` plus 20 candidate timing fields. Every candidate was rejected:

```text
Cannot query field "duration" on type "LowStakesLearning_ReadingAudio".
Also rejected: transcript, segments, timings, cues, captions, words, sentences,
alignment, text, ssml, generatedAt, language, voice, wordTimings, sentenceTimings,
paragraphs, blocks, startTime, endTime
```

Valid fields returned: `audioUrl` only. This is the decisive check: even if a hidden field existed,
GraphQL would have accepted it alongside `audioUrl` and only errored on the invalid ones.

### 5.2 Feature flags

`ProductFeaturesAPI/GetConfiguredFeatures` for this learner mentions only
`enableAudioNarrationForReadings`. Searches for `highlight`, `transcript`, `readAlong`, and `sync`
returned **no** feature names.

### 5.3 GraphQL operations during page load

`fetchReadingSummary` and `fetchReadingAudio` are the only reading-specific operations. All others
are progress, streak, navigation, and XP queries. There is no operation that returns per-block audio
offsets.

### 5.4 Request sequence

Page load and playback produce: the page document, the S3 media GET, `fetchReadingAudio`, and
`fetchReadingSummary`. No request is made when the “highlight” would change, because no such event
exists. Seeking uses the same media element; no network call is triggered.

## 6. Contrast: video lessons do have native cue timing

Re-verified on `Introduction to Generative AI` (`lecture/07Ith`) in the same course, where Coursera
genuinely synchronizes text:

| Aspect | Video lecture | Reading narration |
| --- | --- | --- |
| Timing source | VTT via `/api/subtitleAssetProxy.v1/<id>` | none |
| Cue elements | `span[data-cue][data-cue-index]` | none |
| Active marker | `data-active="true"` | none |
| Cue count observed | 96 | 0 |
| Auto-scroll | yes, transcript container | no |
| Click-to-seek | yes | no |

Observed at 7.21 s of playback: cue index `0` (`data-active="true"`), transcript `scrollTop` 0 while
the first cue is already visible. This is the only native synchronization mechanism in the product
surface inspected.

## 7. Can native timing generate subtitles?

No. To generate SRT/ASS without speech recognition, the pipeline needs at minimum one of:

1. a per-block array `[{start, end, text}]`, or
2. a sentence/word-level timing file (VTT/SRT/JSON) served beside the MP3.

Neither exists. The MP3 itself carries no chapters or ID3 timing tags (previously verified with
ffprobe: 0 chapters, no tags), and the S3 object is presigned per exact path, so sibling
`en.vtt`/`en.json` objects cannot be requested without a new signature.

**Smallest missing piece:** one timing array keyed to CML block or sentence identifiers. Coursera
already renders the blocks; it simply never emits their audio offsets to the client.

## 8. What the observed highlighting most likely was

The reading page itself does not highlight, so the effect came from one of these surfaces. Both
reproduce the “current block is highlighted, page follows” behavior Freeman described:

| Candidate | Why it looks identical | How to confirm |
| --- | --- | --- |
| Browser **Read Aloud** (Edge: `Ctrl+Shift+U`, or the toolbar speaker icon) | Highlights the current sentence/word in a colored box and auto-scrolls; works on any page including Coursera readings | While it highlights, `window.speechSynthesis.speaking` is `true`; Coursera's own `<audio>` is paused or at 0. Audio comes from the OS voice, not the MP3 |
| Browser **extension** (read-aloud / immersive reader type) | Same sentence highlighting and scrolling, page independent | Repeat in an InPrivate window with extensions disabled; highlighting disappears |
| Coursera **video transcript** panel | Native `data-cue` highlighting with auto-scroll and click-to-seek | Only exists on `lecture` items; the panel is open and the highlight tracks video time |
| Coursera **mobile app** read-along | App-only surfaces can differ from web | Not testable from this browser session |

A one-minute discriminator: with highlighting active, check whether Coursera's audio progress is
advancing. If the page audio is paused (or absent) while text is highlighted, the source is
browser/extension TTS. If the highlight tracks `audio.currentTime`, re-open the page and record the
DOM mutation — current code shows this cannot happen, so that result would indicate a new rollout we
have not yet observed.

## 9. Both lessons compared

| Check | Course Overview | About this Optional Lesson |
| --- | --- | --- |
| Player component | `ReadingNarrationPlayer` | same |
| GraphQL operation | `fetchReadingAudio` | same |
| Return type / fields | `LowStakesLearning_ReadingAudio` / `audioUrl` | same |
| Reading viewer | `[data-testid="cml-viewer"]`, static CML | same |
| Timing attributes | none | none |
| Mutations during playback | 0 | 0 |
| Click-to-seek | no | no |
| Feature flag | `enableAudioNarrationForReadings` | same |

No lesson-specific handling exists or is needed.

## 10. Impact on `dl_coursera`

No change is warranted or made.

- Audio download, offline HTML player, MP4 packaging, and SRT/ASS generation are unchanged.
- `dl_coursera/reading_audio.py` remains the only timing producer, and it runs **only** when
  `--generate-audio-subtitles` or `--generate-audio-mp4` is passed:
  `_postprocess_reading_audio()` returns immediately when both are false
  (`dl_coursera_run.py:203-204`). Both flags default to off (`dl_coursera_run.py:362-376`), so
  ordinary downloads never invoke WhisperX.
- Because no native timing exists, “prefer native timing over AI alignment” has no code path to add
  today. If Coursera later exposes block timings, the clean insertion point is the supplement crawl
  result (`url_audio` lives on `CourseMaterialSupplement` in `dl_coursera/define.py`) plus a
  manifest field consumed before `reading_audio.generate_subtitles()`.

## 11. Verification performed

| Step | Command / method | Result |
| --- | --- | --- |
| Static DOM scan | Playwright DOM query over both lessons | no highlight/cue/timing attributes |
| Playback mutation test | `MutationObserver` + 1 Hz sampling, 24 s and 12 s | 0 mutations, 0 background colors, 0 scroll |
| Click test | click first `<p>`, compare `currentTime` | no seek |
| Feature flags | `GetConfiguredFeatures` response | only `enableAudioNarrationForReadings` |
| Field probe | `readingAudio { audioUrl + 20 candidates }` | 20/20 rejected, `audioUrl` only |
| Operation census | capture `operationName` for all `/graphql-gateway` calls | no timing operation |
| Bundle search | 4 decoded `ondemand` bundles plus the stylesheet loader stub | no read-along/karaoke/highlight code |
| Video contrast | lecture `07Ith` transcript | 96 cues, `data-active`, VTT proxy |

Evidence stored outside the repository in
`validation_native_sync/` (decoded bundles, probe scripts, `native_sync_evidence.json`).

## 12. Final answers

1. **How does Coursera know which text block to highlight during reading narration?**
   It does not, on the reading pages. There is no timing data, no active-block state, and no
   highlighting code in the reading player; the only input is `audioUrl`.
2. **Can `dl_coursera` extract the same synchronization and generate ASS/SRT without WhisperX?**
   No, not from Coursera. Native timing exists only for video lessons through VTT (`span[data-cue]`),
   and reading-narration items have no equivalent asset.
3. **Recommended next step:** keep AI alignment optional and off by default (current behavior), and
   confirm the source of the observed highlighting with the one-minute discriminator in Section 8
   before investing in a read-along UI.
