# Known issues and limits

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/media-library-export` · Base commit: `aed415a` · Date: 2026-12-11

| Issue | Status | Detail / action |
|---|---|---|
| Reading narration has no native timings | Accepted limitation | Coursera exposes only `audioUrl` for readings, so SRT/ASS generation requires `--generate-audio-subtitles` and a working WhisperX install. Every transcript word is kept; a sentence that cannot be aligned is listed in `<basename>.subtitle-report.json` rather than given an invented timestamp. |
| WhisperX on Python 3.14 | Environment limitation | `pip index versions whisperx` shows only 3.2.0 for Python 3.14, but 3.2.0 pins `ctranslate2==4.4.0`, which has no Python 3.14 wheel. WhisperX 3.3+ excludes Python 3.14. Use Python 3.10–3.13 for forced alignment; an isolated Python 3.12 venv with WhisperX 3.8.6 succeeded here. |
| NLTK `punkt_tab` data | Resolved for verification | WhisperX sentence splitting requires `python -m nltk.downloader punkt_tab`; it was installed into the isolated venv data directory. |
| Authenticated full-course integration not run | Blocked in this environment | `DL_COURSERA_COOKIES_BASE64` is unset and no cookies file is configured. Offline fixtures and the saved real narration were used instead. Provide a valid cookies file to run the full CLI integration. |
| SKYBOX headset playback not verified | Open | MP4 structure and external subtitle naming were verified with FFprobe; actual SKYBOX VR playback requires a headset test by Freeman. |
| Presigned audio URLs expire | Mitigated | URLs are obtained during crawl and cached with the crawl result. If a saved cache is old enough for URLs to expire, remove `<outdir>/<slug>/.cache` and re-run. |
| MP3 audio is stream-copied into the MP4 | Intentional trade-off | Copying the original MP3 keeps the narration bit-exact and makes the MP4 duration match the MP3 exactly. AAC is used only when FFmpeg cannot copy the source stream. The standalone MP3 is preserved. |
| Signed URL refresh during download | Not implemented | Existing retry logic covers transient failures; expired URLs require a fresh crawl because no authenticated download-time refresh hook was added. |
| Plex/Jellyfin/SKYBOX app playback and library scans not tested | Open | Exports were validated with FFprobe and extracted subtitle cues. Actual server scans, metadata agents, and headset playback require the applications. |
| MKVToolNix is not installed here | Environment limitation | FFmpeg was used for real MKV muxing. The `mkvmerge` command is covered by unit tests but not executed in this environment. |
| Generated narration subtitles have no language code | Accepted limitation | Reading text carries no language metadata; embedded tracks use `und` rather than guessing. Source subtitles such as `name.en.srt` map to `eng`. |
| Cross-page HTML links are not exported | Accepted limitation | The exporter preserves direct media/CSS/JS dependencies of each HTML file; links to other HTML pages are logged and left out rather than copied with broken dependencies. |
| Pre-existing assets are not fingerprinted | Accepted limitation | Media uses source fingerprints and the manifest. An asset that already exists is kept unless `--media-replace` is given; it is not reported as a conflict. |
| Specialization directories use prefix matching | Accepted limitation | A specialization export expands child course directories by numeric prefix or slug fragment. Unusual layouts fall back to treating the specialization root as one course. |
