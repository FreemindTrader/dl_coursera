# Architecture: reading narration support

Repository: `FreemindTrader/dl_coursera` local checkout  
Branch: `master` · base commit: `c4c60dd` · date: 2026-12-11

## Affected flow

1. **`dl_coursera_run.py`**
   - New opt-in flags: `--download-reading-audio`, `--generate-audio-subtitles`,
     `--generate-audio-mp4`, plus alignment device/language/model options.
   - Subtitle/MP4 flags imply audio download.
   - `_options_for_cache()` tracks `download_reading_audio` so a stale `crawl.pkl`
     is not reused when narration support is enabled.
   - After ordinary downloads, `_postprocess_reading_audio()` optionally generates
     external subtitles and MP4 files. Failures are logged and do not remove HTML.

2. **`dl_coursera/Crawler.py` + `dl_coursera/define.py`**
   - When audio download is enabled, the active course session's `branchId` is resolved
     via `/api/onDemandSessions.v1/?q=byCourse`.
   - Reading supplements are queried with GraphQL `fetchReadingAudio`; the returned
     presigned URL is stored as `CourseMaterialSupplement['url_audio']`.
   - CML text is retained on `CourseMaterialSupplementItemCML['text']` for later alignment.
   - Absent audio/narration permission is a warning, not a crawl failure.

3. **`dl_coursera/DLTaskGatherer.py` + `markup.py` + `template/supplement.html`**
   - A download task is added for the original narration file in the same lesson
     directory as the HTML.
   - The HTML receives a relative `<audio controls preload="metadata" src="...">`
     before the reading content. Without audio, the original page is unchanged.
   - A manifest entry links audio path, HTML path, sanitized basename, reading text,
     and lesson name for post-processing.

4. **`dl_coursera/reading_audio.py`**
   - Lazy-loaded optional post-processing utilities.
   - WhisperX forced alignment uses the existing CML text; no ASR transcription stage
     replaces the supplied text. Only words with explicit timings become subtitle cues.
   - Low-confidence words and passages are omitted, so non-spoken reading markup does
     not receive fabricated timing.
   - `write_srt()` and `write_ass()` create external subtitles; ASS text is wrapped and
     styled for readable VR viewing.
   - `create_mp4()` wraps audio in a static H.264 MP4 using FFmpeg. Compatible audio
     (AAC/ALAC) is stream-copied; MP3 is encoded to AAC for broader MP4 compatibility.
     Subtitles are never burned in.

## Output contract

Related files share one sanitized basename in the lesson directory, for example:

```text
01@Course Overview.html
01@Course Overview.mp3
01@Course Overview.mp4
01@Course Overview.ass
01@Course Overview.srt
```

Existing video, SRT subtitle, PDF, quiz, reference, and playlist behavior is unchanged.
