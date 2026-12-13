# Feature comparison — Coursera DL GUI vs our offline platform

Repository reviewed: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform` · HEAD: `a8ae47e`
Comparison clone: `external/coursera-dl-gui` · Commit: `6392631`
Date: 2026-12-13 · Investigation only; no implementation changed.

Path aliases used in this document:

- `GUI:` paths are relative to `external/coursera-dl-gui` (upstream repository).
- `OURS:` paths are relative to `dl_coursera` (our repository).

`Better foundation` is judged against the stated goal — **an excellent offline Coursera learning experience**, not against being a better downloader. `SOURCE-VERIFIED` means directly supported by the cited source; `TEST-VERIFIED` means a test in the repository exercises the behavior; `DOCUMENTED-ONLY` means documentation claims were not corroborated by source.

## 1. Dimension-by-dimension comparison

| Dimension | Coursera DL GUI (Project A) | Our platform (Project B) | Better foundation |
|---|---|---|---|
| Course discovery | Enrolled-course sync and manual slug entry. `GUI:src-tauri/src/client.rs:202-309`, `310-433`; `GUI:src/components/CustomDownloadView.tsx:19-182`. Search is over cached enrolled courses only (`GUI:src/components/CoursesView.tsx:214-219`). | Rescan/import of downloaded archives, search across courses/lessons, collection grouping. `OURS:offline_platform/backend/app/api/routes_library.py:65-133`; `OURS:offline_platform/frontend/src/pages/LibraryPage.tsx:8-166`. | **OURS** for offline discovery; GUI is better for online enrolment browsing. |
| Authentication | Strongest upstream feature: embedded Coursera login window polls native cookie store for `CAUTH`; manual cookie formats accepted. `GUI:src-tauri/src/lib.rs:53-210`; `GUI:src-tauri/src/auth.rs:103-177`; `GUI:src-tauri/src/client.rs:55-84`. | Cookie file or `DL_COURSERA_COOKIES_BASE64`, read-only by downloader; contents never exposed by settings API. `OURS:dl_coursera/Crawler.py:456-474`; `OURS:offline_platform/backend/app/api/routes_settings.py:12-31`. | **GUI** for login UX; ours for credential handling discipline. |
| Download reliability | No HTTP timeout (`GUI:src-tauri/src/client.rs:75-78`); no automatic retries (`GUI:src-tauri/src/downloader.rs:853-895`); size-only skip of videos >100 KB (`GUI:src-tauri/src/downloader.rs:499-508`). Atomic write absent. | Explicit 60 s socket timeout, atomic `.part` writes, skip-existing, failure summary, long-path/name-safety, signed-HTML repair and a live/offline completeness audit. `OURS:dl_coursera_run.py:10-12`, `317-334`, `337-406`; `OURS:dl_coursera/Downloader.py:69-120`; `OURS:dl_coursera/completeness.py:605-786`. | **OURS**, decisively. |
| Download performance | Concurrent manifest resolution (semaphore 12) and download concurrency default 4, forced to 1 when delays enabled; randomized pacing. `GUI:src-tauri/src/downloader.rs:355-357`; `GUI:src-tauri/src/lib.rs:399-457`. | TaskScheduler worker pool in the crawler and alternate backends (curl/aria2/uget/RPC) exist; default builtin downloader is sequential but proven on large certificates. `OURS:dl_coursera_run.py:136-165`; `OURS:dl_coursera/Downloader.py:142-287`. | **GUI** has more concurrency knobs; ours has proven reliability. No evidence our throughput is worse on real full-course runs. |
| Course metadata | `EnrolledCourse` has id/name/slug/description/photo/partner/progress (`GUI:src/store/useAppStore.ts:12-21`), but `progress` is hard-coded `None` (`GUI:src-tauri/src/client.rs:297`). Manifest uses `sanitize_name(slug)` as course name (`GUI:src-tauri/src/downloader.rs:106-108`). No instructor data. | Full relational model: Course (title, description, artwork, source URL, collection, position), Module, Lesson (type, group, duration, available, stable key), Resource, progress and state. `OURS:offline_platform/backend/app/models.py:29-181`; withheld ordering preserved by `OURS:offline_platform/backend/app/services/importer.py:340-514`, `566-675`. | **OURS**, decisively. |
| Video downloading | Lecture MP4 at highest resolution ≤ limit, default 720; UI offers 360/540/720/1080. `GUI:src-tauri/src/downloader.rs:369-415`; `GUI:src/components/SettingsView.tsx:45-55`. | Full lecture subtitles and video tasks, multiple subtitle languages, reading audio MP4 packaging. `OURS:dl_coursera/DLTaskGatherer.py:193-248`, `250-284`; `OURS:dl_coursera/reading_audio.py:599-674`. | **OURS** for breadth; GUI is competitive for simple MP4 selection. |
| Audio-only lessons | Not implemented (`GUI:src-tauri/src/downloader.rs:333`, `369`, `437`; no audio task code). | Importer detects audio-only lessons (`OURS:.../importer.py:266-270`); audio player with synchronized cues (`OURS:.../players.tsx:168-278`). Real archive E2E skipped because no sample exists (`OURS:.../e2e/platform.spec.ts:111-120`). | **OURS**, with the caveat that real end-to-end audio-only playback is not E2E verified. |
| Reading materials | Raw supplement HTML string written from `definition.value` as a `data:` URL; no asset download or rewriting. `GUI:src-tauri/src/downloader.rs:437-465`, `584-651`. | CML/HTML extraction, sanitized local assets, signed-name repair, sandboxed iframe with CSP, transcript endpoint. `OURS:dl_coursera/markup.py:126-160`, `285-295`; `OURS:offline_platform/backend/app/services/reading.py:53-134`; `OURS:offline_platform/backend/app/api/routes_media.py:129-191`. | **OURS**, decisively. |
| Subtitle processing | English only, `.srt` extension only. `GUI:src-tauri/src/downloader.rs:416-432`. README claims VTT/multilingual are `DOCUMENTED-ONLY` (`GUI:README.md:62`). | SRT/VTT preservation and API-side SRT→VTT conversion; player uses native `<track>` cues. `OURS:dl_coursera/DLTaskGatherer.py:224-248`; `OURS:.../routes_media.py:98-127`; `OURS:.../players.tsx:143-155`. | **OURS**. |
| WhisperX integration | Absent. | Optional forced alignment of supplied reading transcripts with lazy import, device selection, SRT/ASS generation and duration-checked MP4 muxing. `OURS:dl_coursera/reading_audio.py:65-77`, `404-458`, `557-674`; CLI flags `OURS:dl_coursera_run.py:612-643`. | **OURS**, uniquely. |
| Jellyfin compatibility | Absent. | NFO show/season/episode builders, artwork/profile export, certificate organization, tested generators. `OURS:dl_coursera/media_export/jellyfin.py:14-219`; `OURS:dl_coursera/media_export/organizer.py:223-348`; `OURS:test/test_jellyfin_nfo.py`. | **OURS**, uniquely. |
| Offline course browsing | Only folder scanning and file counts; fuzzy slug recovery on relaunch. `GUI:src-tauri/src/downloader.rs:1133-1344`, especially `1225-1234`. | Course library, course cards, collection grouping, module/lesson outline, search. `OURS:.../LibraryPage.tsx:8-166`; `OURS:.../CoursePage.tsx:7-139`; `OURS:.../LearnPage.tsx:9-242`. | **OURS**, decisively. |
| Offline video playback | No `<video>` element or player component in `GUI:src/`; files are opened via OS folder command (`GUI:src-tauri/src/lib.rs:321-357`). | Native HTML video with Range requests, tracks, speed, resume and autosave. `OURS:.../players.tsx:61-166`; `OURS:.../routes_media.py:81-95`; `TEST-VERIFIED` by `OURS:offline_platform/frontend/e2e/platform.spec.ts:80+`. | **OURS**, uniquely. |
| Offline reading experience | Raw HTML file only; no viewer. | Sanitized iframe renderer, local asset endpoint, CSP, transcript view. `OURS:.../players.tsx:280-306`; `OURS:.../services/reading.py:53-134`. | **OURS**, uniquely. |
| Learning progress | Download progress only. `EnrolledCourse.progress` is `None`; no lesson progress model. `GUI:src-tauri/src/client.rs:297`; `GUI:src/components/DownloadsView.tsx:192-216`. | `lesson_progress.completed/position_seconds`, `course_state.last_lesson_id`, APIs and UI completion toggles. `OURS:.../models.py:126-155`; `OURS:.../routes_progress.py:21-41`; `OURS:.../LessonView.tsx:34-46`. | **OURS**, decisively. |
| GUI quality | Polished native desktop shell, Radix components, cards, tabs, global progress events, settings. `GUI:package.json:13-44`; `GUI:src/components/*`. | Functional web UI with React Query, Tailwind, responsive pages and E2E coverage; designed for browser/Docker, not a native app. `OURS:offline_platform/frontend/package.json:12-31`; `OURS:.../e2e/*.spec.ts`. | **TIE / context-dependent**: GUI is a better native downloader shell; ours is a better learning UI. |
| Maintainability | Small Rust codebase, no DB, dynamic JSON parsing, no per-file SPDX headers; several dead/one-off paths (macOS cookie extraction, hard-coded slugs). `GUI:src-tauri/src/client.rs:234-240`; `GUI:src-tauri/src/auth.rs:71-101`, `180-341`. | Layered FastAPI services/routes/models, typed API client, schema manifest, extensive tests; ad-hoc additive migration and dual dependency sets are known limits. `OURS:offline_platform/backend/app/`; `OURS:.../database.py:34-45`. | **OURS** for the learning platform; GUI is simpler but narrower. |
| Extensibility | Well-structured command/event boundary, but data model cannot support learning features without new DB, metadata and viewers. | Feature gaps are localized: native packaging/auth UX and more download concurrency. Core offline learner is already extensible through routes/models. | **OURS**: extending working functionality costs less than rebuilding missing layers. |
| Windows deployment | Native Tauri bundle targets all platforms, updater to GitHub releases. `GUI:src-tauri/tauri.conf.json:27-48`. | PowerShell launcher binds `127.0.0.1`; Docker image available but unbuilt on the NAS; frontend needs built `dist`. `OURS:offline_platform/Start-OfflineCoursera.ps1:43`, `140`; `OURS:offline_platform/docker/*`; `OURS:.../main.py:90-98`. | **GUI** for one-file desktop distribution; ours for server/NAS deployment. |
| Long-term architecture | Downloader-first, online-auth-first, metadata-discarded; would require a second application layer to become a learning platform. | Downloader + importer + local DB + viewer + media export already form one coherent offline-learning pipeline. | **OURS**, decisively. |

## 2. Summary scorecard

| Project | Strongest areas | Weakest areas for our objective |
|---|---|---|
| Coursera DL GUI | Native login UX, task-level progress UI, concurrency/throttling controls, native packaging | No offline course model, no viewers, no local progress, no audio/PDF/quiz/asset handling, GPLv3 code reuse risk |
| Our `dl_coursera` platform | Full offline learning loop, structured metadata, reading/audio/subtitle handling, completeness audit, WhisperX and Jellyfin export, tests | Web-server packaging rather than native desktop app; no embedded browser login; no auth when bound beyond loopback; audio-only E2E gap |

## 3. What upstream does better and is worth copying as ideas

1. **Embedded login window** with native cookie-store polling (`GUI:src-tauri/src/lib.rs:53-210`). Our current workflow requires the user to supply a cookie file/env value.
2. **Task-level download feedback**: byte counts per file, overall file count, Retry Failed, Resume Download (`GUI:src/components/DownloadsView.tsx:192-216`, `615-668`). Our API already exposes SSE events and logs; the UI could surface more per-file detail.
3. **Explicit pacing controls** for concurrency and random delays (`GUI:src/components/SettingsView.tsx:192-330`; `GUI:src-tauri/src/lib.rs:399-457`).
4. **Native desktop packaging** via Tauri (`GUI:src-tauri/tauri.conf.json:27-48`).

None of these require replacing our downloader, importer, database or viewer.

## 4. What upstream does not have at all

- Course/homepage/syllabus/module/lesson UI (`GUI:src/components/` has only Courses, CustomDownload, Downloads, Settings, Login, SpecializationEnrollment).
- Video/audio/reading/subtitle viewers (`GUI:src/` contains no player element).
- Persisted course hierarchy or asset manifest (`GUI:src-tauri/src/downloader.rs:32-58`, `960-994`; `GUI:src/store/useAppStore.ts:289-303`).
- Local lesson progress or resume learning (`GUI:src-tauri/src/client.rs:297`).
- WhisperX, Jellyfin NFO, completeness reports, signed-URL repair, reading audio, audio-only lessons.

These are precisely the layers we already built and verified in `OURS:offline_platform/` and `OURS:dl_coursera/`.

## 5. Conclusion

For the stated objective, our platform is the better foundation on 15 of the 20 dimensions, upstream is better on authentication UX, download knobs and native packaging, and GUI quality is context-dependent. Replacing our foundation with upstream would discard a working offline learner and require rebuilding its most valuable layers. The rational path is to **continue our platform** and selectively adopt upstream's login/progress/pacing/packaging ideas.
