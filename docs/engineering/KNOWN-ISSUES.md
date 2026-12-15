# Known issues and limits

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/jellyfin-nfo-and-ibm-certificate` · Base commit: `0457d23` · Date: 2026-12-11

| Issue | Status | Detail / action |
|---|---|---|
| `ungradedLti` labs cannot be downloaded | External limitation | Coursera exposes no downloadable payload for LTI labs. The completeness report lists them as `ACCESS-RESTRICTED` with title, type and reason. |
| `coach` items cannot be downloaded | External limitation | The pre-lab readiness item type is not handled by the downloader; it is reported as `UNSUPPORTED`. |
| Quizzes need `--quiz` | By design | Without the flag the report lists `staffGraded`/`ungradedAssignment` as `UNSUPPORTED` with the instruction to use `--quiz`. |
| CML wrapper tags are flattened | Accepted limitation | Unknown wrappers such as `<thead>` and `<var>` are dropped, while their text and cells are kept (verified: table `<th>` text is present). The wrapper element and its styling are not recreated. |
| Old caches lack skipped items | Accepted limitation | `.cache/crawl.json` written by an older version has no `skippedItems`, so an offline `--verify-only` audit cannot name unsupported types. Use `--cookies`, or re-crawl, to get the full list. |
| Reading narration has no native timings | Accepted limitation | Coursera exposes only `audioUrl` for readings, so SRT/ASS generation requires `--generate-audio-subtitles` and a working WhisperX install. Every transcript word is kept; a sentence that cannot be aligned is listed in `<basename>.subtitle-report.json` rather than given an invented timestamp. |
| WhisperX on Python 3.14 | Environment limitation | `pip index versions whisperx` shows only 3.2.0 for Python 3.14, but 3.2.0 pins `ctranslate2==4.4.0`, which has no Python 3.14 wheel. WhisperX 3.3+ excludes Python 3.14. Use Python 3.10–3.13 for forced alignment; an isolated Python 3.12 venv with WhisperX 3.8.6 succeeded here. |
| NLTK `punkt_tab` data | Resolved for verification | WhisperX sentence splitting requires `python -m nltk.downloader punkt_tab`; it was installed into the isolated venv data directory. |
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
| Coursera exposes no per-item description | External limitation | `onDemandCourseMaterialsItems.v2` returns `name`, `slug`, `timeCommitment` and `contentSummary` but no description. Episode `plot` is therefore empty; course and module plots are real. |
| Course artwork is usually only 200x50 | External limitation | `brandingImage` is a 200x50 JPEG. The 1200x1200 `promoPhoto` is used instead; if it is missing, no poster is written rather than stretching the small image. |
| Square artwork used as Jellyfin backdrop | Accepted trade-off | Coursera usually publishes no landscape course image. A 1200x1200 `promoPhoto` is used for `fanart.jpg`; Jellyfin scales it. |
| Course-mode season posters are absent | Accepted limitation | Coursera has no per-module artwork. Reusing the course poster for every season would be misleading, so `artwork.missing` reports the gap. |
| Old crawl caches lack NFO fields | Accepted limitation | Caches written before this change have no `description`, `partner`, `promoPhoto` or module description. Re-crawl to enrich; missing fields are omitted, not guessed. |
| `validate_library` needs `require_media=False` for metadata-only libraries | By design | Metadata-only exports intentionally have episode NFOs without media. The default still treats unmatched NFOs as orphans for real media libraries. |
| Jellyfin server scan/playback not tested | Open | NFO structure, numbering, pairing and image dimensions were validated locally; an actual Jellyfin scan requires a server and was not run here. |
| Certificate logo is square | Accepted limitation | The certificate API exposes only a 600x600 PNG logo; it is used as the show poster and is large enough to meet the poster rule. |
| Some course `promoPhoto` files are WebP | Resolved | Three courses in this certificate publish 1024x1024 WebP. `artwork.image_size()` now reads VP8X/VP8/VP8L headers, so those season posters are written instead of skipped. |
| Spec archives have no child crawl cache | Resolved | A `--spec` download keeps one crawl cache at the certificate root. `--verify-only --spec` previously reported `items=0` for every child course; the audit now maps the spec cache to the numbered child directories. |
| Certificate manifest recorded `profile: null` | Resolved | `export_certificate_library()` now writes the profile. The live `C:\Coursera\Jellyfin\IBM RAG and Agentic AI\media-library.json` was corrected in place; existing manifests from earlier runs would need a re-export or manual correction. |
| Quizzes were not downloaded for the certificate | By design | `--quiz` was not used, so accessible quizzes are `UNSUPPORTED` ("use --quiz") and locked ones are `ACCESS-RESTRICTED`. 42 + 156 of 418 items are in those categories. |
| Episode duration can exceed source video end | Accepted limitation | One subtitle cue (`S06E07`) ends 0.761 s past the video/audio packets; the file is otherwise packet-identical to the source and within the `max(1 s, 0.5%)` tolerance. |
| VLC playback was not used for verification | Environment limitation | VLC is not installed; FFmpeg/FFprobe 9.0.2 and XML parsing were used for all 110 outputs. |

## 2026-12-13 — google-data-analytics download run

| Issue | Status | Evidence / resolution |
| --- | --- | --- |
| Download hung indefinitely on a Coursera API request | Resolved | Job 1 stalled at 20/96 crawl for >5 min with one ESTABLISHED socket and no CPU/log activity. `dl_coursera_run.py` now sets `socket.setdefaulttimeout(60)` so requests without an explicit timeout fail instead of hanging. Job 2 restarted and crawled normally. |
| Progress showed 90% within seconds | Resolved | `services/downloads.py` advanced progress `+1` per log line. It now parses tqdm's `[ NN%]` and maps it into 10..90, monotonically. Unit test added in `tests/test_downloads.py` (14 tests OK). |
| Some lessons produce filenames like `01@.mp4` / `01@.srt` | Open — upstream data | Coursera's item title is empty for certain items; files contain real data (e.g. 8 KB SRT). Needs name fallback in the downloader and/or importer before the UI can label those lessons well. |
| Platform download options omit downloader features | Open — feature gap | `DownloadOptions` exposes only quizzes, reading_audio, subtitles. The CLI also supports `--verify-download`, `--generate-audio-mp4`, `--export-media-library`, `--fetch-certificate`; to get "everything" in one click these need UI/API options. |
| Job 2 crashed at 99% with `AttributeError: 'str' object has no attribute 'kwargs'` | Resolved in `8b784ab` | `DownloaderBuiltin.download()` returns task kwargs dicts, but `_report_download_failures()` expected `(task, traceback)` tuples. It now accepts both shapes. |
| 13 asset downloads failed with `OSError: [Errno 22] Invalid argument` | Resolved in `8b784ab` | Leaf names were 457–461 chars; Windows allows 255 per component. `safe_component()` now shortens long names with a stable hash, `.filename-map.json` records old -> new, and completed non-empty files are skipped on re-runs. |
| Stored HTML referenced an older signed asset basename | Resolved in `8b784ab` | Coursera's HTML used a different basename from the crawl asset list although both shared expiry/HMAC. `_rewrite_asset_references()` now matches that suffix and repoints refs to the shortened saved file; 13 archive HTML files were repaired in place. |
| Two BigQuery review supplements reported `PARTIAL` despite present assets | Resolved in `8b784ab` | The auditor checked only original long names and ignored `.filename-map.json`. `_has_asset()` now resolves mapped names, including percent-encoded variants. Final live audit: 0 `PARTIAL`, 0 `MISSING` over 9 course reports. |

## 2026-12-13 — Coursera DL GUI evaluation findings

| Issue | Status | Evidence / action |
| --- | --- | --- |
| Reusing upstream GPLv3 source in our MIT project | Open — legal review required | `courseradl/coursera-dl-gui` commit `6392631` is GPL-3.0 (`external/coursera-dl-gui/LICENSE:1-6`); our `LICENSE.txt:1-12` is MIT. A sidecar boundary alone does not settle combined-work obligations. Adopt ideas only until owner/legal review, or relicense/distribute deliberately. |
| Upstream README overstates media support | Open — evaluation finding | PDF slides, VTT and multilingual subtitles are `DOCUMENTED-ONLY` (`external/coursera-dl-gui/README.md:61-63`); source implements English SRT only (`src-tauri/src/downloader.rs:416-432`) and raw supplement HTML (`437-465`). |
| Upstream cannot reconstruct an offline learner from its archive | Open — architectural finding | Hierarchy is flattened into folder paths (`src-tauri/src/downloader.rs:285-353`, `399-449`); no player, progress DB or persisted item semantics. See `docs/engineering/coursera-offline-recommendation.md`. |
| Native desktop packaging remains absent from our platform | Open — product decision | Our launcher binds loopback and Docker deployment is blocked on NAS credentials; Tauri packaging is optional future work, not required for the offline learner. |

## 2026-12-15 — Wrong subtitles on second and later lesson videos (resolved)

| Issue | Status | Evidence / resolution |
| --- | --- | --- |
| Web player showed lesson-1 subtitles after navigating to lesson 2+ | Resolved | `LearnPage.tsx` had no `key` on `<LessonView>` and `VideoLesson` never called `load()`; React reused the `<video>`/`<track>` DOM nodes on SPA navigation and browsers do not re-run media/text-track selection when only `src` attributes change. Fixed with `key={activeLesson.id}`. |
| Android player could feed a raw `.srt` row to ExoPlayer as VTT | Resolved | `PlayerScreen.kt` used `firstOrNull` subtitle + hardcoded `TEXT_VTT`. Now prefers the server-converted VTT companion (negative synthetic resourceId / `.vtt` file) and declares `APPLICATION_SUBRIP` for `.srt` files. |
| Android download resume always restarted from byte 0 | Resolved | `FileDownloader.kt` expected `Content-Range: bytes=N-` but Starlette emits `bytes N-M/total`. Resume now parses the start offset from both forms. |
| Backend subtitle endpoint suspected | Ruled out | Live NAS responses for lessons 1369/1371/1373/1374/1331 are distinct and topically correct; archive video<->SRT durations match per lesson. |
| On-device acceptance of Android playback | Still open | Requires a phone or emulator (airplane-mode playback, progress round-trip). |

## 2026-12-15 — Android downloads stuck at "pending" (resolved) + My Courses parity

| Issue | Status | Evidence / resolution |
| --- | --- | --- |
| Android download jobs stuck at "pending…" forever | Resolved (root cause) | `SyncWorker` lacked a `(Context, WorkerParameters)` constructor and no `WorkerFactory` was configured, so WorkManager could not instantiate it on-device; the queue in Room stayed QUEUED. Custom `WorkerFactory` added to `CourseraOfflineApp`; JVM tests never caught it because WorkManager is Android-runtime only. |
| Downloads screen showed no progress | Resolved | Progress was never persisted during transfer; now batched (256 KB / 5%) into Room. |
| Worker cancelled mid-run marked resources FAILED | Resolved | `CancellationException` now requeues the resource. |
| Whole-specialization downloads | Delivered | Online program cards POST the specialization URL to `/api/downloads` (one NAS job for all courses); ProgramDetail screen queues all program courses to the phone in one tap. |
| Android UI parity with web My Courses | Delivered | `MyCoursesScreen`/`CourseCardModel` port the web model and states verbatim; 2-column grid for phone. |
| On-device acceptance (pending fix, program sync, posters) | Still open | Requires a phone or emulator. |

## 2026-12-15 — Specialization sync crashed the app and downloads never started (resolved)

| Issue | Status | Evidence / resolution |
| --- | --- | --- |
| Tapping "Sync all N courses to phone" made the app exit | Resolved (`da35bff`) | WorkManager `SystemForegroundService` started with `FOREGROUND_SERVICE_TYPE_DATA_SYNC` while the merged manifest declared no `foregroundServiceType`; on API 34 `startForeground` throws `IllegalArgumentException` (captured on the emulator). App manifest now overrides the service with `android:foregroundServiceType="dataSync"` + `tools:node="merge"`. JVM tests never caught it: foreground-service typing is Android-runtime only. |
| Downloads stuck in queue forever | Resolved (two causes) | (1) The FGS crash above killed the worker before any transfer — after the fix, queued files transfer (RUNNING bytes increasing on the emulator). (2) With "Wi-Fi only downloads" ON, the worker carries an `UNMETERED` constraint; on a metered network (emulator 3G) it never runs and rows stay QUEUED — verified via `run-as ... sqlite3`. Toggle the setting off or use Wi-Fi. |
| UI shows "downloading…" with no error for rows that then fail | Open — UX gap | `CourseDetailScreen` labels QUEUED/RUNNING as "downloading…" but FAILED rows lose the suffix and the failure reason is only in Room (`resources.error`); the Downloads screen exposes per-item errors, the course list does not. |
| One video failed with "unexpected end of stream" during emulator acceptance | Resolved (`1607088`) | Pattern was systematic: the NAS drops mid-stream connections under crawler load and SyncWorker had no retry, so each drop permanently failed a file (10 FAILED rows). `SyncWorker.process` now retries up to 3 attempts with backoff; Range resume makes retries cheap. Emulator re-run: FAILED 10 → 0, DONE 4 → 18 (178.6 MB). |
| Emulator screen capture is black via `adb exec-out screencap -p` | Workaround known | gfxstream capture path returns a black frame; use `adb shell screencap /sdcard/x.png` + `adb pull`. |
