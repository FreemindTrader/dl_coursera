# Engineering decisions: reading narration, media export and download completeness

Repository: `FreemindTrader/dl_coursera` · Branch: `fix/complete-coursera-supplements` · Base commit: `9014134` · Date: 2026-12-11

| Decision | Rationale | Evidence |
|---|---|---|
| Treat narration as a reading-supplement feature, not video audio. | Live lesson `contentSummary.typeName=supplement`; reading text is CML and the feature flag is `enableAudioNarrationForReadings`. | `COURSERA_AUDIO_LIVE_INVESTIGATION.md` §A/B |
| Resolve `branchId` from `onDemandSessions.v1?q=byCourse` once per course. | Other endpoint forms returned HTTP 405/400; this form returned 200 with `branchId`, `startedAt`, `endedAt`. | Live investigation; `Crawler._active_branch_id()` |
| Store the presigned URL returned by GraphQL `fetchReadingAudio`; never hardcode it. | URL expires (~6 h) and includes temporary credentials. | Live investigation §B |
| Keep original audio bytes and derive extension from the URL path. | Avoid unnecessary transcoding and do not trust labels such as `audioFormat`. | `AUDIO_ONLY_INVESTIGATION.md` §C; `_audio_extension()` |
| Reuse rendered CML text for alignment. | User requirement forbids a second reading-text extraction pipeline. | `CML` items now carry `text`; `DLTaskGatherer.audio_manifest` |
| Do not invent cue timings for untimed narration. | Live narration has no native timing data. Subtitle files are written only when alignment yields reliable timings. | Live investigation §C/E; `normalize_segments()` |
| Use WhisperX lazily and optionally. | Ordinary downloads must not require PyTorch/WhisperX; CPU fallback is automatic. | `reading_audio.align_transcript()` |
| Group aligned words into clause-level cues within sentences. | Keeps cues readable while every word keeps its real timing. | `_cue_chunks()`; `test_long_sentence_splits_at_real_word_timings` |
| Use H.264 static video + external subtitles in MP4. | SKYBOX target; subtitles must not be burned in. | `create_mp4()` |
| Stream-copy MP3/AAC/ALAC into MP4; encode only when copy fails. | Keeps narration bit-exact and makes the MP4 duration equal the source; the standalone audio is still preserved. | `test_aac_audio_is_stream_copied`, `test_copy_failure_falls_back_to_aac` |
| Invalidate crawl cache when `download_reading_audio` changes. | Old `crawl.pkl` files could otherwise omit narration URLs. | `_options_for_cache()` tests |
| Keep every transcript word; judge confidence per sentence. | Dropping individual low-score words removed spoken text such as `AI` (score 0.427). Unreliable sentences are reported instead of timed. | `test_low_confidence_acronym_is_preserved`, `test_unresolved_sentence_is_reported_without_timing` |
| Split cues at clause punctuation, cap 84 chars / 7 s, wrap to two lines of 42 chars. | Keeps VR subtitles readable without clipping and without dropping words. | `test_long_sentence_splits_at_real_word_timings`, `test_long_cue_wraps_to_at_most_two_lines` |
| Implement media export as a separate read-only subsystem. | The archive is the authoritative educational copy; playback organization must not mutate it. | `media_export/organizer.py`; `test_output_inside_archive_is_rejected` |
| One course = show, one module = season, one playable item = episode. | Matches Coursera structure and Plex/Jellyfin expectations; `--media-season-mode course` covers unusual courses. | `test_scan_uses_metadata_order_titles_and_duplicate_suffix` |
| Prefer `.cache/crawl.json` titles and numeric `NN@` prefixes for order. | Alphabetical sorting loses module/lesson order and truncates titles. | `metadata.py`; real export uses authoritative module/lesson titles |
| Derive names from the plan, not from existing destination listings. | Uniquifying against the filesystem renamed `S01E01 - Title` to `(2)` on every run and defeated incremental export. | `test_repeat_export_is_stable_and_incremental` |
| Use a manifest fingerprint for incremental reuse and treat unknown differing files as conflicts. | Filenames alone cannot prove that a destination came from the same source; existing files must not be silently overwritten. | `manifest.fingerprint`; `test_conflict_preserves_existing_file_until_explicit_replace` |
| SKYBOX uses the source container plus external ASS/SRT; Plex/Jellyfin embed subtitles in MKV. | SKYBOX must never burn subtitles; Plex/Jellyfin prefer embedded tracks. Stream copy avoids quality loss. | Real export: MP4+ASS/SRT vs MKV with two subtitle tracks |
| Embed subtitles with MKVToolNix when available, otherwise FFmpeg; do not burn in. | mkvmerge is the cleanest muxer, but FFmpeg is more commonly installed. | `muxer.py`; fallback test and real FFmpeg mux |
| Use `und` for subtitles without a language suffix. | Guessing a language would fabricate metadata; generated reading subtitles carry no language. | `subtitles.py` language parsing; Plex manifest `language: null` |
| Copy the shared `resource/` tree once per show and rewrite only copied HTML. | Offline reading HTML otherwise loses KaTeX/jQuery dependencies; rewriting the archive would violate immutability. | Real export: 3 HTML refs checked, 0 missing; source unchanged |
| Do not reuse code from `coursera-dl-plex-importer`. | The repository has no LICENSE file, so redistribution is not granted. Its documented behaviour was used as a functional reference only. | License inspection; `COURSERA_MEDIA_LIBRARY_INTEGRATION.md` |
| Audit completeness per outline item, not per folder. | A present HTML page can still be unusable offline; item-level status exposes the exact missing asset instead of a coarse directory count. | `completeness.verify_course()`; `test_statuses_are_classified_per_item` |
| Sanitize and uniquify asset names before rendering HTML. | The HTML `src` must equal the downloaded filename; duplicate or Windows-hostile names previously could collide or fail to resolve. | `markup.normalize_asset_names()`; `test_duplicate_names_get_stable_case_insensitive_suffixes` |
| Resolve percent-encoded local references in the audit. | Browsers decode `%20`; comparing the raw attribute would report an existing file as missing. | `_content_stats()` uses `unquote`; `test_text_images_tables_lists_and_code_are_counted` |
| Write downloads to `.part` and rename on success. | A failed or interrupted transfer must not leave a truncated asset that looks downloaded; the next run repairs it. | `DownloaderBuiltin._dl()`; `test_interrupted_stream_leaves_no_partial_file` |
| Report unsupported, locked and skipped items instead of dropping them. | The user must be able to find labs, coach items and quizzes online even when they cannot be downloaded. | `course['skippedItems']`; `test_unsupported_items_keep_title_type_and_reason` |
| Exit non-zero on download failures and incomplete audits. | Printing `Done :-)` after losing assets is a silent data-loss signal; a non-zero exit makes the gap visible to users and scripts. | `dl_coursera_run.main()`; `VerifyOnlyCliTests` |
