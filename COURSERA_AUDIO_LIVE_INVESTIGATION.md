# Live Authenticated Investigation: Coursera Reading Audio and Scrolling Transcript

Date: 2026-12-11  
Repository: `FreemindTrader/dl_coursera` (local checkout `dl_coursera/`, `master`, `c4c60dd`)  
Prior work: `AUDIO_ONLY_INVESTIGATION.md` (source-code analysis; not repeated here)  
Scope: live browser + API investigation only. No production code was modified. No cookies, tokens, or signed query parameters are reproduced.

---

## A. Browser Findings

### Session method

- The pre-existing Chrome session could not be attached: no Chrome/Edge process had a CDP debug port and the IDE browser had no tabs.
- A dedicated Microsoft Edge debug session was launched with a separate profile (`--remote-debugging-port=9222`), and Freeman signed in interactively. Playwright connected over CDP; all evidence below came from that authenticated session.
- Target tab title: `Course Overview | Coursera`.

### Lesson identity

| Field | Value |
|---|---|
| Lesson URL | `https://www.coursera.org/learn/develop-generative-ai-applications-get-started/supplement/bu2ip/course-overview` |
| Course slug | `develop-generative-ai-applications-get-started` |
| Course ID | `1Ek76wAuEfCm2BKpUCEabw` |
| Session branch ID | `branch~Yh46JsugEfGf_RL_5W_m-Q` |
| Item ID / slug | `bu2ip` / `course-overview` |
| `contentSummary.typeName` | **`supplement`** |
| `contentSummary.definition.assetTypeName` | `cml` |
| Lesson / module ID | `JBNtC` / `2w5TK` |
| Feature flag | `enableAudioNarrationForReadings: true` |
| Audio duration | 265.944 s (4:25) |

**Important classification correction:** this is not a `lecture` item with a hidden audio source. It is a **reading supplement** whose text is authored as CML and whose audio is generated narration, enabled by a feature flag. `dl_coursera` already accepts `supplement` items (`dl_coursera/Crawler.py:557,571-574,615-616`), so the gap is narrower than the prior report assumed: the reading text is already reachable; only the narration audio is missing.

### Player DOM

- Sticky container: `<div data-testid="audio-player" class="css-g7575k">`.
- Media element: `<audio src="<signed S3 URL>" preload="metadata" data-testid="audio-element" autoplay>`.
- Controls: Play button, time display `0:00 / 4:25`, `aria-label="Audio progress"` slider (`aria-valuemax=265.944`), `Playback rate` button, Mute button, and an `autoplay-settings-button`.
- Reading content: `<div data-testid="cml-viewer" class="css-1wvi3yz">` containing ordinary `<p>`, `<heading>`, `<list>`, `<li>` markup. Each paragraph contains nested `<span><span>…</span></span>` wrappers, but **no timing data attributes**.
- No transcript button, no `[data-cue]` elements, no `data-active` attributes, no registered `CSS.highlights`.

---

## B. Audio Findings

### Endpoint and metadata

The audio URL is obtained through Coursera's internal GraphQL gateway:

```text
POST https://www.coursera.org/graphql-gateway?opname=fetchReadingAudio
operation: fetchReadingAudio($courseId: ID!, $branchId: ID!, $itemId: ID!)
variables: { courseId: "1Ek76wAuEfCm2BKpUCEabw",
             branchId: "branch~Yh46JsugEfGf_RL_5W_m-Q",
             itemId: "bu2ip" }
selection: lowStakesLearning { readingAudio(courseId:, branchId:, itemId:) { audioUrl } }
```

Response (sanitized): `lowStakesLearning.readingAudio.audioUrl` is an absolute S3 URL of the form:

```text
https://audio-narration-for-readings.s3.amazonaws.com/audio/atoms/JnWmxQAwEfCxqBLTTUiM6Q%406/en.mp3?<signed-query-redacted>
```

The signed query uses AWS SigV4 (`X-Amz-Expires=21599`, ~6 hours) and includes a temporary session token. Obtaining the URL requires the authenticated session; the media GET itself uses the presigned URL.

The `branchId` used above was resolved from the observed authenticated flow:
`GET /api/onDemandSessionMemberships.v1/?q=activeByUserAndCourse&courseId=...&includes=sessions` → linked `onDemandSessions.v1[].id` → `GET /api/onDemandSessions.v1/{sessionId}?fields=branchId,courseId,...`.

### Media format (verified by download + ffprobe)

| Property | Value |
|---|---|
| HTTP content type | `audio/mpeg` |
| Container / codec | `mp3` / `mp3` |
| Bitrate | 160000 |
| Sample rate / channels | 24000 Hz / 1 (mono) |
| Duration | 265.944 s |
| Chapters / ID3 tags | 0 / none |
| Delivery | Progressive download (one media GET), no HLS/DASH manifest |

This is a **genuine MP3**, unlike the previously observed video `sources.audio` entries labelled `audio/mp3` that actually served AAC-in-MP4. No transcoding is needed: download the presigned URL directly and save as `.mp3`.

### Download strategy

1. Authenticate, resolve `courseId`, active session `branchId`, and `itemId`.
2. POST `fetchReadingAudio` to obtain `audioUrl`.
3. GET `audioUrl` directly (the signed query is sufficient); save as `audio.mp3`.
4. Do not attempt to extract audio from a video; this item has no video resource.

---

## C. Transcript Findings

### Origin and structure

The transcript is the reading text itself. It comes from:

```text
GET https://www.coursera.org/api/onDemandSupplements.v1/{courseId}~{itemId}
    ?includes=asset
    &fields=openCourseAssets.v1(typeName),openCourseAssets.v1(definition),minimumDurationToComplete
```

Response: `linked.openCourseAssets.v1[0].definition` with `dtdId: "supplement/1"` and `value` containing CML XML (`<co-content><text>…</text><heading>…</heading><list>…</list></co-content>`). This is the same endpoint used by `Crawler.crawl_supplement()` at `dl_coursera/Crawler.py:739-740`, via `URL_SUPPLEMENT` at `dl_coursera/define.py:72-78`.

### Timing and synchronization: none for this lesson

Evidence collected from the live page:

- The transcript response contains **no cue table, word timing, sentence timing, VTT, SRT, or JSON segments** — only text.
- No network response for this item contained `subtitlesVtt`, `subtitlesTxt`, or any timing field. Those fields belong to video lectures.
- DOM inspection: `[data-testid="cml-viewer"]` contains plain `<p>` elements; no element has a `data-start`, `data-end`, `data-time`, `data-cue`, or `data-active` attribute.
- `CSS.highlights` was available in the browser but empty.
- A `MutationObserver` on the reading container recorded **zero attribute or childList mutations** while the audio was played at t=0, 30, 90, 180, and 250 seconds.
- The scroll position of the reading container remained `0` at all tested positions.
- Player JavaScript (`en.61.15145a6f314b1fb410a7.js`) shows `components_ReadingAudioContainer` calling GraphQL `fetchReadingAudio` and rendering `components_ReadingNarrationPlayer` with props `audioUrl`, `onPlay`, `onPause`, `onSpeedChange`, `onSeek`, `onComplete`, `onEnd`. There is no transcript or timing prop; `onSeek` only resets completion state.
- Clicking text in the reading does not seek; no `onClick` timing handler exists on the text.

**Conclusion:** this specific audio-only lesson has an untimed transcript. Coursera does not expose native synchronization metadata for it in the web app. Any implementation must not invent timestamps or simulate highlighting/auto-scroll for this item.

### Contrast: standard video lectures do have native timing

For comparison, the video lecture `qWIsr` in the same authenticated course was inspected:

- Subtitle response: `GET /api/subtitleAssetProxy.v1/<id>?…` → `Content-Type: text/vtt`.
- Transcript panel button: `button[aria-label="Transcript"]` (`data-testid=item-tool-panel-button-transcript`).
- Cue elements: `span[data-cue]`, with `data-cue-index`, `data-active="true"` for the current cue, `role="button"`, and `aria-label="play video from <text>"`.
- Observed behavior while playing: cue 1 at 0 s → cue 2 at ~9 s → cue 11 at ~51 s → cue 24 at ~96 s.
- Auto-scroll: transcript container `scrollTop` changed from 0 to 1269 when the active cue moved out of view.
- Click-to-seek: clicking cue 5 changed `video.currentTime` from 114.533 s to 20.53 s.

This is the mechanism worth reproducing for lessons that actually have VTT timing. It does not apply to the target reading-narration lesson.

---

## D. Evidence

All fixtures are sanitized: signed query strings, cookies, authorization headers, and user IDs were removed.

| File | Contents |
|---|---|
| `live_investigation/fixtures/lesson_metadata.json` | Course/branch/item IDs, `contentSummary.typeName=supplement`, CML asset type, feature flag |
| `live_investigation/fixtures/reading_audio.json` | GraphQL operation, variables, sanitized `audioUrl`, ffprobe result |
| `live_investigation/fixtures/reading_transcript.json` | `onDemandSupplements.v1` endpoint and CML excerpt; `native_timing_data: null` |
| `live_investigation/fixtures/video_transcript_reference.json` | VTT cue DOM contract and observed highlight/scroll/seek behavior |
| `live_investigation/fixtures/poc_verification.json` | Minimal POC verification results |
| `live_investigation/fixtures/page_snapshot_verification.json` | Offline page-copy verification results |

DevTools observations are saved as raw sanitized captures in the scratch directory (`tmp_browser/evidence/`) and include `requests.json`, `responses.json`, `api_bodies.json`, `graphql_responses.json`, `dom_inspection.json`, `sync_observation.json`, `video_sync.json`, and `js_context.json`.

Reproducible steps:

1. Open the lesson URL in an authenticated Coursera browser session.
2. Open DevTools → Network; reload. Observe `POST /graphql-gateway?opname=fetchReadingAudio` and `GET /api/onDemandSupplements.v1/...~bu2ip`.
3. Start audio playback; observe the S3 media request and the static reading text.
4. For the VTT comparison, open `/learn/develop-generative-ai-applications-get-started/lecture/qWIsr/course-introduction`, click `Transcript`, and observe `text/vtt` plus `span[data-cue]` updates.

---

## E. Proof of Concept

Location: `live_investigation/poc/`

| File | Description |
|---|---|
| `audio.mp3` | Downloaded narration (5,318,880 bytes; 265.944 s) |
| `transcript.txt` / `transcript.md` | Reading text extracted from CML, 86 paragraphs, no timestamps |
| `player.html` | Minimal self-contained offline player; transcript embedded inline to avoid `file://` CORS |
| `course_overview_offline.html` | Single-file page copy matching the live screenshot: MP3 embedded as a data URI, custom audio bar (play/pause, seek, rate, skip, info, autoplay), and the CML-rendered reading (headings, paragraphs, bullet lists). 7,101,656 bytes. |

Player capabilities: audio playback, playback-rate buttons, scrollable text, and a visible notice explaining that no native timing exists. Because the source has no timing data, **synchronized highlighting, automatic scrolling, and click-to-seek are deliberately not simulated**. The JS includes an optional hook for a future timed VTT file.

Verification (Edge, `file://`, no network):

| Check | Result |
|---|---|
| Audio loaded (`duration`) | 265.944 s, `readyState=4` |
| Audio played | `currentTime=1.43` after 1.5 s, not paused |
| Transcript rendered | 86 paragraphs, first paragraph correct |
| Speed control | `playbackRate=1.5` after clicking 1.5× |
| External HTTP(S) requests | 0 |
| Page errors | 0 |

Additional verification of `course_overview_offline.html`: duration 265.944 s; playback after seeking to 30 s advanced correctly; 11 headings, 42 paragraphs and 33 list items rendered; rate button changed to 1.25×; 0 external requests; 0 page errors.

POC is successful for offline audio + transcript. Synchronized scrolling could not be demonstrated because the native lesson has no timing data.

---

## F. Implementation Plan for `dl_coursera`

Additive changes only; no engine rewrite.

1. **`dl_coursera/define.py`**
   - Add a GraphQL operation constant and payload builder for `fetchReadingAudio` (courseId, branchId, itemId).
   - Add an endpoint/helper for active session membership → session `branchId`.
   - Extend `CourseMaterialSupplement` (`define.py:209-217`) with an optional `url_audio` field, or add a small `ReadingAudio` model.

2. **`dl_coursera/Crawler.py`**
   - During course crawl, resolve the active session `branchId` once and retain it on the `Course` object (`define.py:151-161`).
   - In `crawl_supplement()` (`Crawler.py:739-749`), after CML extraction, call `fetchReadingAudio` when the feature is enabled; store the returned URL on the supplement. Guard failures: absence of audio must not break existing supplement downloads.

3. **`dl_coursera/DLTaskGatherer.py`**
   - In `_gather_supplement()` (`DLTaskGatherer.py:231-239`), add a download task for `audio.mp3` when a URL is present, using the existing `_add_dl_task()` (`72-73`).
   - Write `transcript.txt`/`transcript.md` from the CML text; do not generate timestamps.
   - Optionally emit a `player.html` from a new template that follows the POC; only enable highlighting/auto-scroll if a timed transcript is actually available.

4. **`dl_coursera_run.py`**
   - Pass `branchId` into the crawl result, and add any new crawl-affecting option to `_options_for_cache()` (`43-45`) to invalidate stale `crawl.pkl` files.

5. **Backward compatibility**
   - `lecture`, quiz, references, videos, SRT subtitles, PDFs, `playlist.m3u`, directory naming, and all CLI flags remain unchanged.
   - Supplements without narration keep producing only the existing HTML.

6. **Regression tests**
   - Unit tests using the saved fixtures: supplement classification, GraphQL payload, audio URL extraction, MP3 task creation, untimed transcript handling.
   - Live integration test against `bu2ip`: assert `audio.mp3`, `transcript.txt`, and `player.html` exist; ffprobe confirms MP3; POC opens offline with no external requests.
   - Standard video course regression: verify MP4 + SRT output unchanged and VTT-based highlighting remains a future enhancement, not a change to this fix.

---

## Completion Criteria

- [x] Actual authenticated audio lesson inspected (live Edge session, provided URL).
- [x] Audio delivery mechanism identified (GraphQL `fetchReadingAudio` → presigned S3 MP3).
- [x] Transcript delivery identified (`onDemandSupplements.v1` CML text).
- [x] Synchronization mechanism understood: **none for this lesson**; VTT cue mechanism documented for video lectures as contrast.
- [x] Reproducible download approach documented.
- [x] Isolated POC attempted and verified (offline audio + transcript; no fabricated sync).
- [x] Required `dl_coursera` changes documented.
- [x] No production code modified; no commit or push performed.

### Final answers

- **Audio delivery:** GraphQL `fetchReadingAudio` returns a ~6-hour signed S3 URL to a genuine 160 kbps MP3; progressive download, no transcoding.
- **Transcript delivery:** CML reading text via `onDemandSupplements.v1`; untimed.
- **Synchronization:** no native timing for this reading-narration lesson; do not invent cue timings. Coursera's VTT-based cue highlighting/auto-scroll exists only for video lessons.
- **Offline reproduction:** audio + static transcript + simple player works fully offline; synchronized scrolling cannot be reproduced faithfully without native timing data.
- **Implementation complexity:** low-to-medium — additive changes in four files plus one template; the existing download engine needs no changes.
