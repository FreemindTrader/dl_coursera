# Coursera DL GUI — architecture and capability analysis

Repository analysed: `https://github.com/courseradl/coursera-dl-gui`
Local clone: `external/coursera-dl-gui` · Commit: `6392631cea821ce310f032993c1051bcd496eb23` (2026-09-26)
Comparison repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform` · HEAD: `a8ae47e`
Date: 2026-12-13 · Task type: investigation only; no implementation changed.

Evidence labels follow `Governance/Evidence-and-Verification.md`: `SOURCE-VERIFIED` means the claim was read directly from a named file and line range; `DOCUMENTED-ONLY` means a README/docs claim was not corroborated by source; `INFERRED` means reasoned from source but not directly observed at runtime. No upstream application was launched or authenticated in this task, so no runtime claim is made.

## 1. Executive answer

Coursera DL GUI is a **native downloader and download-status manager**, not an offline course player. It has a polished Tauri/React shell and useful authentication UX, but its persisted data model is a flat list of download tasks plus a JSON download-status cache. It does **not** persist the course hierarchy, item semantics, instructor information, local lesson progress, or a local media/reading viewer.

- `SOURCE-VERIFIED`: `CourseManifest` contains only `course_name`, `slug`, `is_spec`, `photo_url`, `tasks`, `total_files`, `total_size_est` (`src-tauri/src/downloader.rs:32-41`); `DownloadTask` contains `id`, `title`, `url`, `relative_path`, byte counts, status and error (`src-tauri/src/downloader.rs:10-20`).
- `SOURCE-VERIFIED`: the hierarchy is fetched but immediately converted into folder strings such as `{module_folder}/{lesson_folder}/{file_label}` (`src-tauri/src/downloader.rs:313-353`, `399-400`, `418-419`, `448-449`). No module/lesson/item objects are returned to the UI or written to disk.
- `SOURCE-VERIFIED`: the React source has no `<video>`, `<audio>`, subtitle track, or iframe-based viewer; all `progress` fields refer to download state or Coursera's online progress field (`src/store/useAppStore.ts:20`, `73-91`; `src/components/DownloadsView.tsx:192-216`; Grep over `src/` found no player element).

Therefore it is **not** a better starting point than our existing offline learning platform for the stated objective, “a complete offline Coursera learning experience”. Its useful ideas are the native login window, visible task-level download progress, throttling controls, and desktop packaging.

## 2. Architecture

| Layer | Implementation | Evidence |
|---|---|---|
| Desktop shell | Tauri 2, single main window, bundle target `all`, updater enabled | `src-tauri/tauri.conf.json:2-48` |
| Rust runtime | `AppState` holds `Arc<Mutex<Option<CourseraClient>>>`, `Arc<Mutex<Option<CourseManifest>>>`, `Arc<Mutex<bool>>` downloading flag, and output directory | `src-tauri/src/lib.rs:14-19` |
| Frontend | React 19 + Vite + Tailwind 4 + Radix primitives + Zustand 5 | `package.json:13-56`; `src/main.tsx`; `src/App.tsx` |
| IPC | `#[tauri::command]` functions: auth, enrollment, specialization details, prepare/status/download, output directory, open folder, start/cancel download, settings | `src-tauri/src/lib.rs:21-53`, `212-252`, `254-357`, `359+`; `src/store/useAppStore.ts` |
| Events | Rust emits `download_progress`; `Layout.tsx` installs a global listener and updates Zustand | `src-tauri/src/downloader.rs:60-71`, `568-578`; `src/components/Layout.tsx:32-49` |
| Auth storage | Cookies written to `<config_dir>/coursera-studio/cookies.txt`; CSRF token parsed from cookies and sent as `x-csrf3-token` | `src-tauri/src/auth.rs:35-46`, `103-177`; `src-tauri/src/client.rs:55-84` |
| Download metadata storage | `<config_dir>/coursera-studio/downloads_db.json`, a JSON map of slug to `CourseDownloadInfo` | `src-tauri/src/downloader.rs:43-58`, `960-994` |
| UI state persistence | Zustand `persist` under `"coursera-studio-storage"`, but `partialize` persists only settings, course cache, last-fetch time and download-status map. `activeManifest`, `liveTasks`, `currentProgress`, user and enrolled courses are in-memory only. Theme is separate `localStorage` state. | `src/store/useAppStore.ts:1-2`, `153-305`, especially `289-303`; `src/components/ThemeProvider.tsx:30`, `33`, `62` |
| Filesystem layout | `~/Downloads/Coursera` default, overridable via `set_output_directory`; numbered folder names built from module/lesson/item slugs | `src-tauri/src/lib.rs:268-271`, `314-319`; `src-tauri/src/downloader.rs:73-97`, `316`, `323`, `399-400`, `418-419`, `448-449` |

There is no SQLite, SQLx or rusqlite dependency (`src-tauri/Cargo.toml:16-35`) and no application-level database. Persistence is: a cookie text file, a JSON status map, Zustand browser state, and the downloaded files themselves.

### Communication path

`React component` → `invoke()`/`@tauri-apps/api` → `#[tauri::command]` in `src-tauri/src/lib.rs` → `CourseraClient`/`build_course_manifest` → `DownloadProgressEvent` emitted from Rust → global listener in `Layout.tsx` → Zustand update → progress UI. This is a conventional Tauri command/event design and is technically sound for download feedback; it does not by itself provide course navigation or learning state.

## 3. Existing GUI — what is actually implemented

| Screen / feature | Status | Evidence and limit |
|---|---|---|
| My Enrolled Courses | Implemented | `get_enrolled_courses` (`src-tauri/src/lib.rs:226-231`) → card grid with 5-minute cache, search, `CachedImage` cover, partner badge, description and **download** status bar (`src/components/CoursesView.tsx:67-484`, especially `87-93`, `133-179`, `214-219`, `313-397`, `400-474`). |
| Course Slug DL / Specialization entry | Implemented | Slug text input, specialization checkbox, numbering separator; calls `get_specialization_details` or `prepare_course_download` then switches to Downloads (`src/components/CustomDownloadView.tsx:19-182`, `43-73`; `src/components/SpecializationEnrollmentView.tsx:32-363`). No catalogue browser. |
| Active Downloads | Implemented | Two tabs: Downloaded Library and Active Download Queue; per-task icons/status, byte/file totals, Retry Failed, Start/Resume Download (`src/components/DownloadsView.tsx:40-785`, `192-216`, `407`, `481-503`, `529`, `615-668`). |
| Settings | Implemented | Resolution 360/540/720/1080, delay toggle + min/max + videos-only, concurrency 1-10 (forced to 1 with delays), output folder, profile/logout (`src/components/SettingsView.tsx:24-409`, `45-55`, `192-354`, `356-407`). |
| Course thumbnails/descriptions | Implemented for online catalogue data | `CachedImage` loads remote `photo_url`; description is the line-clamped API `description` field (`src/components/CachedImage.tsx:14-79`; `src/components/CoursesView.tsx:313-370`; `src/store/useAppStore.ts:12-21`). Not derived from the downloaded archive. |
| Course discovery | Implemented as enrolled-course sync and manual slug entry | `src-tauri/src/client.rs:202-309`, `310-433`; no offline discovery of downloaded courses as learning material. |
| Download progress tracking | Implemented | Byte-level `DownloadProgressEvent` emitted per task (`src-tauri/src/downloader.rs:60-71`); global listener updates Zustand (`src/components/Layout.tsx:33-55`). |
| Course homepage / overview / objectives / instructors | Not implemented | No component or data field for objectives or instructors; `EnrolledCourse` carries only id/name/slug/description/photo/partner/progress (`src/store/useAppStore.ts:12-21`). |
| Syllabus / module navigation / lesson navigation | Not implemented | Hierarchy exists only transiently in `gather_course_items` and is discarded after `relative_path` strings are built (`src-tauri/src/downloader.rs:313-353`). No navigation component. |
| Video/audio/HTML viewer, synchronized subtitles | Not implemented | No `<video>`, `<audio>`, track element or player module in `src/`; no HTML viewer component. |
| Downloaded resource browsing | Partial | `get_all_downloaded_items` and `get_courses_download_status` scan the output directory (`src-tauri/src/lib.rs:280-311`; `src-tauri/src/downloader.rs:1149+`), but present files, not a structured lesson resource list. |
| Local learning progress / resume learning / completion | Not implemented | Download resume exists; `progress` fields are download completion, and `EnrolledCourse.progress` is hard-coded `None` in the API parser (`src-tauri/src/client.rs:297`). Every UI “resume” means resume a file download (`src/components/DownloadsView.tsx:536`, `src/components/CoursesView.tsx:451`). No persisted lesson-progress model. |

Conclusion: the frontend is a **good downloader UI** but not a foundation that can be incrementally turned into a Coursera-like learner without adding essentially all of the navigation, viewing, metadata and progress layers. Those layers already exist in our platform.

## 4. Download engine

### 4.1 Verified feature matrix

| Requested capability | Status | Source evidence |
|---|---|---|
| Video lectures | Implemented | `onDemandLectureVideos.v1/{course_id}~{item_id}` parsed for `sources.byResolution`, one MP4 task chosen (`src-tauri/src/downloader.rs:369-415`). |
| Multiple resolutions | Implemented with caveat | `max_resolution` defaults to 720; the **highest** resolution at or below the limit is chosen, with a fallback to the lowest available (`src-tauri/src/downloader.rs:378-395`). The UI offers 360/540/720/1080 (`src/components/SettingsView.tsx:45-55`). The README claim of 1080p is possible only when the API exposes that key (`README.md:61`). |
| Subtitles SRT/VTT | Partial | Only `subtitles.en` is read and written as `.srt` (`src-tauri/src/downloader.rs:416-432`). No `.vtt` code exists. README's “multilingual … `.vtt` and `.srt`” is `DOCUMENTED-ONLY` (`README.md:62`). |
| Audio-only lessons | Not implemented | No audio task creation; only `lecture` and `supplement` item types are processed (`src-tauri/src/downloader.rs:333`, `369`, `437`). No `mp3`/audio handling found. |
| Reading pages | Partial | Supplement HTML is fetched from `onDemandSupplements.v1` and written as a `data:text/html,...` URL (`src-tauri/src/downloader.rs:437-465`, `584-651`). Embedded images, CSS, scripts and relative assets are not rewritten or downloaded. |
| PDFs | Not implemented in source | No `pdf` token or asset-download logic in `src-tauri/src/`. README's PDF claim is `DOCUMENTED-ONLY` (`README.md:63`). |
| Supplementary resources | Not implemented beyond raw reading HTML | Only `definition.value` HTML is handled; `assets` are not enumerated (`src-tauri/src/downloader.rs:444-465`). |
| Course structure | Transient only | Modules/lessons/items are read to build folder paths; not persisted (`src-tauri/src/downloader.rs:285-353`). |
| Course metadata | Partial | Course name in manifest is `sanitize_name(slug)`, not the real title (`src-tauri/src/downloader.rs:106-108`); enrolled course title/description/photo come from online API and are not saved into the archive (`src-tauri/src/client.rs:248-293`). No instructor field. |
| Specializations | Implemented for download planning | `onDemandSpecializations.v1` returns `courseIds`; child courses are enumerated (`src-tauri/src/downloader.rs:110-115`; `src-tauri/src/client.rs:310-433`). |
| Resume interrupted downloads | Implemented for files | `Range: bytes=N-` requests with append mode and HTTP 416 handling (`src-tauri/src/downloader.rs:711-715`, `742-761`, `783-848`); existing HTML/SRT and videos over 100 KB are skipped and marked complete (`src-tauri/src/downloader.rs:483-511`, `590-613`, `655-672`); `downloads_db.json` records counts and status (`960-994`). Size-only completion can accept a truncated file. |
| Authentication | Implemented | One-click Tauri login window polls native cookie store for `CAUTH`; manual cookie text is also accepted (`src-tauri/src/lib.rs:54-210`; `src-tauri/src/auth.rs:35-46`, `103-177`; `src-tauri/src/client.rs:55-84`). |

### 4.2 Coursera API interactions observed in source

- `GET /api/adminUserPermissions.v1?q=my` and `GET /api/onDemandReferences.v1/?courseId=…&q=courseListed` for identity/name (`client.rs:89-104`); a scrape of `https://www.coursera.org` HTML for `userJson`/`userData` (`client.rs:118-184`).
- `GET /api/memberships.v1?includes=courseId&q=byUser&userId=…` (`client.rs:202`, `219`) and `GET /api/courses.v1?ids=…&fields=name,slug,description,photoUrl,promoPhoto,partnerIds…` (`client.rs:247-250`).
- `GET /api/onDemandSpecializations.v1?q=slug&slug=…&includes=…` (`client.rs:311-314`; `downloader.rs:110-115`).
- `GET /api/onDemandCourses.v1?q=slug&slug=…` (`downloader.rs:272-283`).
- `GET /api/onDemandCourseMaterials.v2/?q=slug&slug=…&includes=modules,lessons,items&fields=…&showLockedItems=true` (`downloader.rs:285-291`).
- `GET /api/onDemandLectureVideos.v1/{courseId}~{itemId}?includes=video&fields=onDemandVideos.v1(sources,subtitles)` (`downloader.rs:369-375`).
- `GET /api/onDemandSupplements.v1/{courseId}~{itemId}?includes=asset&fields=openCourseAssets.v1(typeName,definition)` (`downloader.rs:437-442`).
- `POST /api/openCourseMemberships.v1` (`client.rs:433-440`) and `POST /api/onDemandSpecializationMemberships.v1` (`client.rs:451-461`) for enrolment.
- Coursera JSON is parsed as `serde_json::Value` throughout; typed structs exist only for transfer objects, not for the Coursera payloads (`client.rs`, `downloader.rs`).

### 4.3 Critical question — is enough structure preserved?

**No.** `SOURCE-VERIFIED`:

1. The crawler does read `onDemandCourseMaterialModules.v1`, `onDemandCourseMaterialLessons.v1` and `onDemandCourseMaterialItems.v2`, including `name`, `slug`, `contentSummary.typeName` and ordering (`downloader.rs:285-353`).
2. It only keeps `lecture` and `supplement` items (`downloader.rs:333`).
3. Each item is converted into `DownloadTask` records whose only durable semantic fields are a display `title` and a filesystem `relative_path` (`downloader.rs:10-20`, `399-400`, `418-419`, `448-449`).
4. `CourseManifest` returned to the frontend and the JSON `downloads_db.json` both omit module/lesson/item identity, descriptions, locked state, item type and ordering independent of folder names (`downloader.rs:32-58`, `960-994`). The in-memory manifest is also excluded from Zustand persistence by `partialize` (`src/store/useAppStore.ts:289-303`).
5. The persisted archive is a tree of numbered files; on relaunch `get_all_downloaded_items` reconstructs a `DownloadedItem` by scanning that tree and fuzzy-matching folder names to slugs, not by reading structured metadata (`downloader.rs:1133-1344`, fuzzy logic `1225-1234`).

The downloader therefore preserves enough information to **replay a download** and to show file counts. It does not preserve enough to reconstruct a faithful Coursera course interface. Folder names are an implicit encoding of hierarchy, but they are lossy: no descriptions, no lesson grouping metadata, no unavailable/locked item list, no asset manifest, no completion state.

## 5. Licensing and dependencies

- Upstream `LICENSE` is **GNU General Public License v3, 29 June 2007**, copyright 2026 Mubashar Hussain (`LICENSE:1-6`). `README.md:17` also declares GPL-3.0.
- Our repository has an **MIT License** template (`dl_coursera/LICENSE.txt:1-12`).
- Key Rust dependencies: Tauri 2 and dialog/fs/opener/process/shell plugins, tokio, reqwest with rustls and cookies, serde, regex, dirs (`src-tauri/Cargo.toml:13-35`).
- Key frontend dependencies: React 19, Zustand 5, Radix UI primitives, Tauri API/plugins, Tailwind 4, Vite 7 (`package.json:13-56`).
- No Python dependency or sidecar is present in the upstream repository; `src-tauri/tauri.conf.json:27-38` has no `externalBin` entry.

Licensing interpretation is **flagged, not resolved**: copying GPLv3 source into an MIT-licensed product, or distributing a combined desktop application that links GPLv3 code, can create GPLv3 source-distribution obligations. Running two programs as separate processes may change the analysis, but merely using a sidecar boundary does not automatically avoid it if the programs form one combined work. This needs review by the owner/legal counsel before reusing upstream code rather than ideas.

## 6. Reliability observations

- `CourseraClient` is built with headers and rustls but **no request timeout** (`src-tauri/src/client.rs:75-78`). A stalled HTTP response can block a request indefinitely, the same class of bug we already fixed in our Python downloader with `socket.setdefaulttimeout(60)`.
- No retry/backoff loop is visible in `download_single_task`; failed tasks emit an error event and stop (`src-tauri/src/downloader.rs:553-581`). README describes throttling, which is implemented in the start-download path (`src-tauri/src/lib.rs:359-367`), but throttling is not retry recovery.
- Manual `sanitize_name()` truncates names to 80 characters using byte slicing (`src-tauri/src/downloader.rs:86-97`). On non-ASCII names this can split a UTF-8 character; no hash or collision handling is recorded. Our Python path now shortens with a stable hash and records a filename map.
- Reading HTML is stored verbatim from `definition.value`; no local asset resolution is performed (`downloader.rs:444-465`, `584-651`), so archived readings can contain broken remote references.
- `check_existing_files` marks any existing video over 100,000 bytes as complete (`downloader.rs:499-508`); a truncated file can be treated as finished. Range resume assumes the server honours `Range` (`downloader.rs:711-761`, `783-848`).
- `get_enrolled_courses` substitutes three hard-coded example slugs when the membership list is empty (`src-tauri/src/client.rs:234-240`), which can present misleading courses.
- `clear_webview_storage` only handles macOS paths (`src-tauri/src/auth.rs:71-101`); it is a no-op on Windows/Linux. `enroll_in_specialization_all` discards enrollment errors (`src-tauri/src/client.rs:451-469`).
- A specialization download crawls every `courseIds` entry regardless of enrolment (`src-tauri/src/downloader.rs:143-155`), so unenrolled courses can fail the batch.
- The 80-character `sanitize_name()` truncation uses byte slicing (`downloader.rs:86-97`), which can split a UTF-8 code point (`INFERRED`); no hash or collision map is recorded.

## 7. Overall assessment

Coursera DL GUI is a competent, modern **downloader UI** with better native authentication ergonomics and a clean event-driven progress model. It is not an offline learning platform: it has no local course model, no structured archive metadata, no viewers, and no learning progress. Its downloader is narrower than ours (lecture video + English SRT + raw reading HTML) and lacks our verified completeness audit, reading-audio pipeline, WhisperX alignment, Jellyfin export and structured importer.

The reusable value is architectural inspiration, not code: one-click login, task-level progress, throttling controls and native packaging. Licensing and the absence of preserved hierarchy make direct code reuse a poor trade for our objective.
