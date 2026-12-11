# Investigation: Native Audio-Only Lesson Support in `FreemindTrader/dl_coursera`

Date: 2026-12-10  
Repository: `https://github.com/FreemindTrader/dl_coursera`  
Local checkout: `dl_coursera/` (cloned for this investigation)  
Branch: `master`  
HEAD: `c4c60ddab20080f8bf52f765f17952b630ae1cda` (2026-11-02, "Revise project description in pyproject.toml")  
Working tree: clean before this report was added; no production code was modified.

Scope: source-code investigation plus read-only public-API probing. No cookies, tokens, or presigned URL values are reproduced in this report.

---

## A. Executive Summary

**Audio-only support: NO (PARTIAL only at the API-data level).**  
The fork does not read, classify, download, or preserve any native audio resource. It only downloads MP4 video URLs from `onDemandVideos.v1.sources.byResolution[].mp4VideoUrl`. Live probing confirms that Coursera *does* expose audio data in the same response (`sources.audio`, HLS audio-only variant), but this fork ignores it.

**Scrolling subtitle support: NO.**  
The project downloads SRT subtitle files only. It does not download WebVTT or plain-text transcripts even though both fields are requested in the API query, and it has no player template or HTML/JS to highlight or auto-scroll a transcript.

Key evidence in one line: `dl_coursera/Crawler.py:698-701` selects only `mp4VideoUrl`; `dl_coursera/DLTaskGatherer.py:174-189` writes only `.mp4` and `.srt`; `dl_coursera/resource/template/` contains no player.

Important live finding: a field labelled `audioFormat: audio/mp3` actually served an MP4 container with an AAC audio stream (`ffprobe`: `aac,audio`). Any implementation must derive the saved extension from the served bytes/MIME type, not from the `audioFormat` label.

---

## B. Source Code Evidence

### Development environment / baseline

| Item | Evidence |
|---|---|
| Development SOP | `DEVELOPMENT.md:1-11` — venv, `pip install -e ".[dev]"`, `pre-commit install` |
| Python requirement | `pyproject.toml:14` (README), `pyproject.toml:10`; requires `>=3.10` |
| Runtime dependencies | `pyproject.toml:36-42`: `requests`, `jinja2`, `tqdm`, `beautifulsoup4` (plus `lxml` used by `markup.py:73`) |
| Entry point | `pyproject.toml:64-65`: `dl_coursera = "dl_coursera_run:main"`; implementation at `dl_coursera_run.py:224-296` |
| Tests | `test/test_api.py`, `test/test_misc.py` (4 tests total) |
| Build/publish | `pyproject.toml`, `.github/workflows/publish.yml`, `dl_coursera_nuitka.py` |

### Execution flow traced in the actual fork

1. **Authentication** — `dl_coursera_run.py:91-119` creates a `requests.Session`, calls `login()`, checks slug existence, and validates cookies against `learning-how-to-learn`. `Crawler.login()` at `dl_coursera/Crawler.py:427-445` loads a Netscape cookie file from `--cookies` or `DL_COURSERA_COOKIES_BASE64`. `Crawler.login()` at `Crawler.py:950-953` makes this idempotent.

2. **Course discovery** — `dl_coursera/define.py:18-33` defines `URL_COURSE_1` and `URL_COURSE_2`. `Crawler.crawl_course()` at `Crawler.py:527-618` fetches course metadata and the material graph, builds `id2item`, `id2lesson`, and module trees.

3. **Lesson classification (first rejection point)** — `Crawler.py:543-561`:
   - Explicitly skipped `typeName`s: `exam`, `phasedPeer`, `discussionPrompt`, `gradedProgramming`, `programming`, `ungradedLti`, `notebook`, `ungradedLab` (`Crawler.py:545-555`).
   - Only `lecture`, `supplement`, and quiz types are accepted (`Crawler.py:557`); any unknown `typeName` is logged and **skipped** (`Crawler.py:557-561`).
   - Locked items are skipped (`Crawler.py:563-565`).
   - Only three model objects are constructed: `CourseMaterialLecture`, `CourseMaterialSupplement`, `CourseMaterialQuiz` (`Crawler.py:567-578`). There is no audio-only item type.
   - **Consequence:** an audio-only lesson whose `contentSummary.typeName` is not one of the accepted values is dropped before any media lookup. The exact `typeName` for such lessons is unverified here (see Section C).

4. **Lecture resource extraction (second rejection point)** — `Crawler.crawl_lecture()` at `Crawler.py:688-730`, using `URL_LECTURE_1` from `define.py:54-60`:
   - `Crawler.py:692` iterates `d['linked']['onDemandVideos.v1']`.
   - `Crawler.py:694-696` reads **only** `subtitles`; `subtitlesVtt` and `subtitlesTxt` are requested in the URL but never read.
   - `Crawler.py:698-701` reads `sources.byResolution`, sorts resolution keys lexicographically, takes the last key, and reads `mp4VideoUrl`. There is no `.get()` guard: if `byResolution` is absent or empty, this raises `KeyError`/`IndexError`, gets retried 3 times by `TaskScheduler` (`lib/TaskScheduler.py:196-208`), then is recorded as a failure. **This is exactly where a lesson with only audio sources would be rejected.**
   - `Crawler.py:703-705` creates a `Video` object; `Crawler.py:707-730` handles lecture assets (external URLs and `asset` IDs).

5. **Asset API requests audio fields but discards them** — `define.py:99-105` requests `audioSourceUrls,videoSourceUrls,videoThumbnailUrls,fileExtension,tags`. However, `Crawler.crawl_assets()` at `Crawler.py:922-939` uses only `_['url']['url']`, `_['name']`, and `fileExtension`. `audioSourceUrls` is never read anywhere in the repository (verified by a full-text search: only one occurrence, in `define.py:102`).

6. **Data models** — `define.py:197-206` (`CourseMaterialLecture`: `videos`, `assets` only), `define.py:244-250` (`Video`: `url_video`, optional `subtitles`), `define.py:253-259` (`Asset`: `id`, `url`, `name`). No duration, audio, playlist, VTT, TXT, or timestamp-segment fields exist.

7. **Download task creation** — `dl_coursera/DLTaskGatherer.py`:
   - `148-160`: lesson → lecture/supplement/quiz dispatch.
   - `162-172`: lecture → videos and assets.
   - `174-177`: video filename is hard-coded as `%02d@.mp4`; URL comes from `url_video`.
   - `179-189`: subtitle selection and `%02d@.srt` / `%02d@.<lang>.srt` tasks.
   - `191-203`: `playlist.m3u` contains only video nodes, so audio could not appear there today.
   - `205-229`: `_select_subtitles()` implements `--subtitles` filtering.
   - `265-266`: generic asset download uses the asset name sanitized by `15-16`.
   - `66-85`, `139-172`: directory tree construction; slugs are truncated to 40 chars by `19-21`.

8. **Download engine is URL-agnostic** — `dl_coursera/Downloader.py:67-76` (`DownloaderBuiltin`) streams any URL to any filename; curl/aria2/uGet/RPC backends at `97-242` are equally generic. **The engine itself needs no changes** for audio, VTT, or TXT. The only URL rewrite is for GitHub blobs (`Downloader.py:23-30`).

9. **CLI / cache** — `dl_coursera_run.py:43-45` caches crawl results and invalidates only when the `quiz` option changes. Any new crawl-affecting option (e.g. audio mode) must be added here, otherwise stale `crawl.pkl` files will hide the new fields. Main flow: `285-289`.

10. **Templates** — `dl_coursera/resource/template/` contains only `aria2_input_file`, `curl_input_file`, and `supplement.html`. There is no audio player template, no `<audio>` tag, and no transcript-highlighting JavaScript anywhere in the repository.

### Test coverage

`test/test_api.py:12-31` tests an expired-cookie path; `test/test_api.py:34-54` tests two slug lookups but is skipped without `DL_COURSERA_COOKIES_BASE64`; `test/test_misc.py:4-8` tests the PyPI version lookup. There are **no tests** for `crawl_lecture`, subtitle selection, task gathering, or file naming.

---

## C. Coursera API Findings

### What was verified live

All probing was read-only, unauthenticated, and limited to the public course `learning-how-to-learn`. No credentials were available: `DL_COURSERA_COOKIES_BASE64` is unset in the Python environment, and the authenticated tests were skipped accordingly. No presigned URLs, cookies, or tokens are quoted below.

- `onDemandCourseMaterials.v2` returned 80 items: `lecture` 57, `supplement` 10, `staffGraded` 5, `phasedPeer` 2, `ungradedAssignment` 6. No item name/slug contained `audio`, `listen`, or `podcast`. Therefore **no actual audio-only lesson was available for inspection**, and its `typeName` remains unverified.
- A sampled lecture (`Introduction to the Focused and Diffuse Modes`) returned `onDemandVideos.v1` with keys: `id`, `sources`, `subtitles`, `subtitlesTxt`, `subtitlesVtt`.
- `sources` keys: **`audio`, `byResolution`, `playlists`**. All 57 sampled lectures had `sources.audio`; none lacked `byResolution`.
- `sources.audio` is a list of objects with `audioFormat`, `bitrate`, and an absolute presigned `url`. Sample: `audioFormat = "audio/mp3"`, `bitrate = 64000`.
- Despite that label, the URL responded with `Content-Type: video/mp4`, began with an `ftyp` box, and `ffprobe` reported a single stream: `aac,audio`. **The original audio is AAC inside an MP4 container (m4a-like), not MP3, in this sample.** Progressive download over a presigned URL, not a manifest.
- `sources.byResolution` contained 240p–1080p; each entry had `mp4VideoUrl`, `previewImageUrl`, `webMVideoUrl`.
- `sources.playlists.hls` returned `application/x-mpegurl`. The master playlist had video variants plus a **64 kbps `CODECS="mp4a.40.2"` variant with no video codec**, i.e. an audio-only HLS rendition. There was no separate `AUDIO=` group. `playlists.mpeg-dash` returned an HTML "API Route Does Not Exist" page in this public probe.
- `subtitles`, `subtitlesVtt`, `subtitlesTxt` are language-keyed maps with **relative** URLs such as `/api/subtitleAssetProxy.v1/...`, so `Crawler.py:696` prefixing `URL_ROOT` is currently correct.
  - `subtitles` → `text/srt` (first line `1`).
  - `subtitlesVtt` → `text/vtt` (WebVTT cues with start/end timestamps).
  - `subtitlesTxt` → `text/plain`, no timestamps. Default `requests` decoding produced mojibake; explicit UTF-8 decoding is required.
- `assets.v1` was queried for two real asset IDs with the `audioSourceUrls` field requested. Returned element keys were `fileExtension`, `id`, `name`, `tags`, `typeName`, `url`; **`audioSourceUrls` was absent**. The `audioSourceUrls` string in `define.py:102` is therefore an unverified field, not a working audio path.

### What is not verified

- The `contentSummary.typeName` and endpoint payload of a genuine audio-only lesson (audio player, spoken lecture, auto-scrolling transcript, no MP4). This requires a known course slug and a valid enrolled session.
- Whether such lessons expose `sources.audio` only, a different `onDemand*` API, or an audio asset referenced by a supplement/reading item.
- Whether `subtitlesTxt` for such lessons carries any timing metadata (the sampled TXT did not).
- Whether word-level timestamps are available; no evidence of them was found. Only cue-level (sentence/phrase) timing in SRT/VTT was observed.

Public documentation and community sources consulted agree that the `onDemand*` endpoints are undocumented internal APIs, that subtitles/transcripts are per-language tracks, and that timestamped "segments" are derived from cue files rather than returned as a dedicated API field. Coursera's learner help article confirms the user-facing downloads are a WebVTT subtitle file and a text transcript file.

---

## D. Missing Functionality

| Area | Gap | Impact |
|---|---|---|
| A. Resource discovery | No classification for audio-only items; unknown `typeName` is skipped (`Crawler.py:543-561`); `byResolution` is mandatory (`Crawler.py:698-701`) | Audio-only lesson is either dropped or crashes the crawl task |
| B. Audio extraction | `sources.audio` and `sources.playlists` are never read | Original audio and HLS audio-only variant are unavailable locally |
| C. Download engine | None | Existing backends already handle arbitrary URLs |
| D. Data models | `Video` has no audio/VTT/TXT/playlist fields (`define.py:244-250`) | No representation to pass to task gathering |
| E. Transcript preservation | `subtitlesVtt` and `subtitlesTxt` requested but ignored (`define.py:57`, `Crawler.py:694`); only `.srt` written (`DLTaskGatherer.py:183-189`) | No reusable WebVTT, no Markdown transcript, no segments |
| F. Offline playback | No player template or JS | No synchronized highlighting, auto-scroll, click-to-seek, or speed control |
| G. Cache | `_options_for_cache()` tracks only `quiz` (`dl_coursera_run.py:43-45`) | Newly crawled audio fields may not reach existing users |

---

## E. Recommended Implementation (minimum, additive)

**Design principle:** add fields and code paths; do not change MP4/PDF/supplement behavior, naming, or CLI defaults.

1. **Models (`dl_coursera/define.py`)** — extend `Video` with optional keys (`url_audio`, `audio_format`, `bitrate`, `url_vtt`, `url_txt`, `playlists`) or add a small `Audio` model and an `audios` list on `CourseMaterialLecture` (`define.py:197-206`). Keep existing `url_video` and `subtitles` keys intact.

2. **Discovery (`dl_coursera/Crawler.py`)**
   - In `crawl_course()` (`543-561`), do not silently drop unknown item types: log them and record raw `contentSummary` for diagnosis. If a real audio-only lesson uses a new `typeName`, map it to the lecture path.
   - In `crawl_lecture()` (`688-705`), replace the mandatory `sources.byResolution` chain with guarded lookups:
     - collect each `sources.audio` entry (`url`, `audioFormat`, `bitrate`);
     - collect `sources.playlists.hls` / `mpeg-dash` as fallbacks;
     - collect `subtitlesVtt` and `subtitlesTxt` alongside `subtitles`;
     - create an audio-only `Video`/`Audio` entry when `byResolution` is empty;
     - log a warning (not a crash) for unknown source shapes.
   - Leave `crawl_assets()` (`922-939`) alone; the `audioSourceUrls` field is not a reliable path.

3. **Task gathering (`dl_coursera/DLTaskGatherer.py`)**
   - Add `_gather_audio()` writing `audio.m4a`/`audio.mp3` (extension chosen from served MIME/magic bytes) and `_gather_transcript()` writing `transcript.vtt`, `transcript.srt`, `transcript.txt`, and generated `transcript.md`.
   - Apply `_select_subtitles()` (`205-229`) to all three transcript maps so `--subtitles` keeps working.
   - Write `transcript.md` as plain text plus `## [HH:MM:SS.mmm]` cue headings derived from VTT/SRT. **Never synthesize timestamps if the source has none**; for TXT-only content, write the text without invented timings.
   - Add a self-contained `player.html` via `_add_file_task()` (`75-76`) using a new template under `dl_coursera/resource/template/`.
   - Optionally include audio entries in `playlist.m3u` (`191-203`) without removing video entries.

4. **Offline player (new template, no dependencies)**
   - `<audio controls src="audio.m4a">` (relative path, fully offline).
   - Embed parsed transcript cues as inline JSON in the HTML to avoid `file://` `fetch()` CORS limitations; alternatively reference `transcript.vtt` via `<track kind="captions">` for native captions.
   - Highlight the active cue where `start <= audio.currentTime < end`; call `scrollIntoView({block:'center'})` only when the active cue changes; make each cue clickable (`audio.currentTime = start; audio.play()`).
   - Add playback-rate buttons using `audio.playbackRate` (0.75×–2×).
   - Keep all CSS/JS inline; no CDN or network calls.

5. **CLI and cache (`dl_coursera_run.py`)** — add new crawl-affecting options to `_options_for_cache()` (`43-45`) or bump a cache version, so existing users do not reuse old `crawl.pkl` files. No new flag is required if audio support is additive by default.

6. **Backward compatibility checklist** — keep `.mp4` filenames and `NN@` ordering (`DLTaskGatherer.py:174-189`), preserve slug truncation (`19-21`), keep `playlist.m3u`, keep supplement/quiz/references rendering (`244-263`, `Crawler.py:620-658`), and keep all existing CLI flags (`dl_coursera_run.py:235-266`).

Target output for an audio-only lesson:

```text
Course/
  Module-01/
    Lesson-01/
      audio.m4a
      transcript.vtt
      transcript.srt
      transcript.md
      player.html
```

---

## F. Testing Strategy

1. **Unit tests (no network):** add fixtures for `onDemandVideos.v1` payloads with (a) audio-only `sources`, (b) both audio and `byResolution`, (c) relative vs absolute subtitle URLs, (d) missing VTT/TXT. Assert model fields, generated task list, filenames, and that SRT/VTT/TXT selections honor `--subtitles`.
2. **Transcript tests:** verify VTT cue parsing (`start`, `end`, `text`), Markdown headings, UTF-8 decoding, and that a TXT-only fixture produces no fabricated timestamps.
3. **Live integration test (requires valid cookies and a known audio-only lesson slug):** run the CLI, confirm the lesson is classified, confirm `audio.*`, `transcript.*`, and `player.html` exist, and confirm the crawl log has no "unknown typeName" or retry failures for that item.
4. **Media validation:** run `ffprobe` on the saved audio (expect an audio stream; note the `audio/mp3` label may still be AAC/MP4) and check HLS fallback variants for `mp4a` codecs.
5. **Player smoke test:** open `player.html` from disk, verify highlighting/auto-scroll, click-to-seek, and speed control with the browser offline.
6. **Regression:** rerun `python -m unittest discover -v` (current baseline: 4 tests, 2 skipped) and a standard video course download; compare MP4/SRT/PDF/supplement output with the pre-change tree.

---

## G. Implementation Readiness

**Partially ready — coding of the generic support can begin now; live confirmation of the specific audio-only lesson type is still needed.**

Sufficient information exists to implement audio-source extraction, guarded video handling, VTT/TXT preservation, and the offline player. The one blocking unknown is the exact API representation of the user's specific audio-only lesson type. Before finalizing classification logic, capture one authenticated response from an enrolled session for that lesson (course slug, item id, `contentSummary.typeName`, and `onDemandLectureVideos.v1` JSON with credentials redacted).

**Estimated complexity:** low-to-medium — additive changes in roughly four existing files plus one new HTML template; no downloader-engine rewrite. The offline player and live validation dominate the effort.

**Required next input:** a course slug containing the audio-only lesson and a valid cookies file (or `DL_COURSERA_COOKIES_BASE64`) for one live capture. Do not hard-code a guessed `typeName` until that capture is available.

---

## Verification Matrix

Status legend: **Supported** = confirmed by source and exercised path; **Not implemented** = no code path exists; **API available, code absent** = live API exposes data but the fork ignores it; **Requires live test** = needs an audio-only lesson session.

| Capability | Status | Evidence |
|---|---|---|
| Standard MP4 download | Supported (source + live API) | `Crawler.py:698-705`, `DLTaskGatherer.py:174-177`; live `byResolution[].mp4VideoUrl` present |
| Native MP3 download | Not implemented; MP3 label unverified | `sources.audio` ignored; sample label `audio/mp3` served AAC/MP4 bytes |
| Native M4A download | API data available, code absent | `sources.audio[0].url` served MP4/AAC; no reader in repo |
| AAC audio download | API data available, code absent | `ffprobe` reported `aac,audio` for the audio URL |
| HLS audio download | Not implemented; audio-only variant exists | `sources.playlists.hls` ignored; 64 kbps `mp4a.40.2` variant observed |
| VTT subtitles | Not implemented (field requested, ignored) | `define.py:57`, `Crawler.py:694` only reads `subtitles` |
| SRT subtitles | Supported | `Crawler.py:694-696`, `DLTaskGatherer.py:183-189`; live `text/srt` |
| Timestamped transcripts | Partial | Timestamps exist in VTT/SRT; `subtitlesTxt` is untimed and unused; no Markdown/segments generated |
| Synchronized scrolling subtitles | Not implemented | No player template or JS in repository |
| Offline audio playback | Not implemented | `playlist.m3u` contains video nodes only (`DLTaskGatherer.py:191-203`) |

Confirmed by source code: all "Supported" and "Not implemented" rows above. Confirmed by execution: public API field shapes and media formats described in Section C; existing test suite (`Ran 4 tests ... OK (skipped=2)`). Requires live authenticated testing: genuine audio-only lesson classification and its exact API payload.

---

## Completion Criteria

- [x] Repository cloned; branch/HEAD/Python/dependencies/entry points/tests/architecture recorded.
- [x] Relevant source code examined; full auth-to-output flow traced with file/function/line references.
- [x] Audio-only capability assessed: **NO**.
- [x] Synchronized transcript capability assessed: **NO** (timed source data exists but is unused).
- [x] Missing functionality identified and implementation plan documented (Sections D and E).
- [x] Findings saved in the repository as `AUDIO_ONLY_INVESTIGATION.md`.
- [x] No production code modified, no commit or push performed.

### Final answers

- **Audio-only support: NO.** The API exposes audio data, but this fork never reads it.
- **Scrolling subtitle support: NO.** Only SRT files are downloaded; no player exists.
- **Estimated implementation complexity: low-to-medium.** Additive changes across roughly four files plus one HTML template; no downloader-engine rewrite.
- **Can coding begin immediately? Partially.** Generic audio, VTT/TXT, and player support can start now. Final validation against the reported audio-only lesson requires one live capture from an enrolled account, because that lesson's `typeName` and payload were not available here.
