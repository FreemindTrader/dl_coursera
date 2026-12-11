# Engineering decisions: reading narration

Repository: `FreemindTrader/dl_coursera` · Branch: `master` · Base commit: `c4c60dd` · Date: 2026-12-11

| Decision | Rationale | Evidence |
|---|---|---|
| Treat narration as a reading-supplement feature, not video audio. | Live lesson `contentSummary.typeName=supplement`; reading text is CML and the feature flag is `enableAudioNarrationForReadings`. | `COURSERA_AUDIO_LIVE_INVESTIGATION.md` §A/B |
| Resolve `branchId` from `onDemandSessions.v1?q=byCourse` once per course. | Other endpoint forms returned HTTP 405/400; this form returned 200 with `branchId`, `startedAt`, `endedAt`. | Live investigation; `Crawler._active_branch_id()` |
| Store the presigned URL returned by GraphQL `fetchReadingAudio`; never hardcode it. | URL expires (~6 h) and includes temporary credentials. | Live investigation §B |
| Keep original audio bytes and derive extension from the URL path. | Avoid unnecessary transcoding and do not trust labels such as `audioFormat`. | `AUDIO_ONLY_INVESTIGATION.md` §C; `_audio_extension()` |
| Reuse rendered CML text for alignment. | User requirement forbids a second reading-text extraction pipeline. | `CML` items now carry `text`; `DLTaskGatherer.audio_manifest` |
| Do not invent cue timings for untimed narration. | Live narration has no native timing data. Subtitle files are written only when alignment yields reliable timings. | Live investigation §C/E; `normalize_segments()` |
| Use WhisperX lazily and optionally. | Ordinary downloads must not require PyTorch/WhisperX; CPU fallback is automatic. | `reading_audio.align_transcript()` |
| Group aligned words into sentence-level cues. | User requirement: sentence-level default, word-level may remain internal. | `_sentences_from_words()` |
| Use H.264 static video + external subtitles in MP4. | SKYBOX target; subtitles must not be burned in. | `create_mp4()` |
| Copy AAC/ALAC audio into MP4; encode MP3 to AAC. | MP4/SKYBOX compatibility while preserving the original file separately. | `create_mp4()` tests |
| Invalidate crawl cache when `download_reading_audio` changes. | Old `crawl.pkl` files could otherwise omit narration URLs. | `_options_for_cache()` tests |
| Drop low-confidence WhisperX words and whole low-confidence passages. | Real alignment scored spoken passages ≥0.76 mean and non-spoken markup 0.38–0.42 mean; forced timings for markup would be misleading. | Alignment diagnostic; `test_whisperx_word_key_and_confidence_filter` |
| Wrap ASS text at 60 characters and enable `WrapStyle: 0`. | FFmpeg render showed long unwrapped ASS dialogue was clipped horizontally. | `ass_preview_wrapped.png`; `test_ass_wraps_long_sentences` |
