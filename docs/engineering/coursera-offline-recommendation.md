# Architectural recommendation — offline Coursera learning platform

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform` · HEAD: `a8ae47e`
Upstream evaluated: `courseradl/coursera-dl-gui` commit `6392631`
Date: 2026-12-13 · Investigation only; no implementation changed.

Companion reports:

- `coursera-dl-gui-architecture-analysis.md`
- `coursera-dl-gui-feature-comparison.md`
- `coursera-offline-architecture-options.md`

## A. Executive summary

**No. Coursera DL GUI is not a better foundation for our offline Coursera learning platform than our existing implementation.**

It is a well-built native **downloader**: good login UX, clear task-level progress, pacing controls and desktop packaging. But its persisted model is a flat download manifest plus JSON file-count aggregates; it discards the course hierarchy after using it to build folder names. It has no local course homepage, syllabus, module/lesson navigation, video/audio/reading viewer, subtitle synchronization, local progress database or resume-learning behavior. Turning it into our target product would mean rebuilding most of what we already built and verified.

Recommendation: **Option B — continue our Python + FastAPI + React platform**, and selectively adopt upstream's ideas (embedded-login UX, per-file progress detail, pacing controls, optional native packaging) without importing GPLv3 source. Option C (Tauri shell + Python sidecar) should be reopened only if native desktop installability becomes a first-class requirement.

## B. Coursera DL GUI — existing capabilities (verified)

| Capability | Evidence |
|---|---|
| Tauri 2 desktop shell, React 19 frontend, Zustand, 15 Rust commands | `GUI:src-tauri/tauri.conf.json:2-48`; `GUI:src-tauri/src/lib.rs:14-19`, `507-523`; `GUI:package.json:13-56` |
| Embedded Coursera login window polling native cookies for `CAUTH`, plus manual cookie support | `GUI:src-tauri/src/lib.rs:53-210`, `33-43`; `GUI:src-tauri/src/auth.rs:35-46`, `103-177`; `GUI:src-tauri/src/client.rs:55-84` |
| Enrolled-course cards, thumbnails, descriptions, search, download status | `GUI:src/components/CoursesView.tsx:67-484`; `GUI:src/components/CachedImage.tsx:14-79` |
| Manual slug download, specialization enrollment, active download queue | `GUI:src/components/CustomDownloadView.tsx:19-182`; `GUI:src/components/SpecializationEnrollmentView.tsx:32-363`; `GUI:src/components/DownloadsView.tsx:40-785` |
| Lecture MP4 selection by resolution, English SRT, raw supplement HTML | `GUI:src-tauri/src/downloader.rs:369-432`, `437-465`, `584-651` |
| File-level resume via `Range`, append and 416 handling; concurrency and random pacing controls | `GUI:src-tauri/src/downloader.rs:711-848`; `GUI:src-tauri/src/lib.rs:399-457`; `GUI:src/components/SettingsView.tsx:192-330` |
| Cookie and download-status persistence in JSON/text files | `GUI:src-tauri/src/auth.rs:35-46`; `GUI:src-tauri/src/downloader.rs:960-994` |

README claims about PDF slides, multilingual VTT subtitles and complete syllabus export (`GUI:README.md:61-66`) are `DOCUMENTED-ONLY`; no corresponding source path was found.

## C. Missing capabilities — what would have to be built

1. **Offline course model and importer** — no DB dependency, no module/lesson/item persistence; relaunch relies on folder scanning and fuzzy slug matching (`GUI:src-tauri/Cargo.toml:16-35`; `GUI:src-tauri/src/downloader.rs:1133-1344`).
2. **Course homepage, syllabus, module and lesson navigation** — no components exist (`GUI:src/components/Layout.tsx:57-79` lists only four views).
3. **Viewers** — no `<video>`, `<audio>`, track/HTML/resource viewer in `GUI:src/`.
4. **Local progress and resume learning** — no lesson-progress table; `EnrolledCourse.progress` is hard-coded `None` (`GUI:src-tauri/src/client.rs:297`).
5. **Download breadth** — no audio-only lessons, PDFs, supplementary assets, quizzes, non-English subtitles or local asset rewriting (`GUI:src-tauri/src/downloader.rs:333`, `369`, `416-465`).
6. **Media/exports** — no WhisperX alignment, SRT/ASS generation, audio MP4 packaging or Jellyfin NFO.
7. **Security for readings** — no sanitizer/CSP equivalent to `OURS:offline_platform/backend/app/services/reading.py:53-134`.
8. **Reliability hardening** — no HTTP timeout or automatic retries (`GUI:src-tauri/src/client.rs:75-78`; `GUI:src-tauri/src/downloader.rs:853-895`); size-only completion can accept truncated files (`GUI:src-tauri/src/downloader.rs:499-508`).

## D. Source-code evidence for the critical conclusion

The decisive chain is:

1. Upstream **does fetch** the hierarchy: `/api/onDemandCourseMaterials.v2` with modules, lessons and items (`GUI:src-tauri/src/downloader.rs:285-291`), then nested loops build `ItemToProcess` with ids, slugs, names and type (`GUI:src-tauri/src/downloader.rs:293-353`, `213-223`).
2. It **keeps only** `lecture` and `supplement` items (`GUI:src-tauri/src/downloader.rs:333`).
3. Each item becomes a `DownloadTask` whose durable fields are `title`, `url`, `relative_path` and byte/status counters (`GUI:src-tauri/src/downloader.rs:10-20`, `399-400`, `418-419`, `448-449`).
4. `CourseManifest` has no hierarchy or metadata fields (`GUI:src-tauri/src/downloader.rs:32-41`); the active manifest is in memory and excluded from Zustand persistence (`GUI:src/store/useAppStore.ts:289-303`).
5. `downloads_db.json` stores only `CourseDownloadInfo` aggregates (`GUI:src-tauri/src/downloader.rs:43-58`, `960-994`); the archive root name is derived from the slug, not the real course title (`GUI:src-tauri/src/downloader.rs:106-108`).

Therefore the downloader preserves enough to replay a download and count files, **not enough to reconstruct the Coursera experience**. Any UI built from it would infer structure from numbered folder names.

By contrast, our platform already persists the full course/module/lesson/resource/progress model (`OURS:offline_platform/backend/app/models.py:29-181`), preserves withheld items at their online positions (`OURS:.../services/importer.py:340-514`, `566-675`), serves video/audio/reading resources locally (`OURS:.../routes_media.py:63-191`) and renders learners with synchronized subtitles and completion (`OURS:.../components/players.tsx:61-306`; `OURS:.../components/LessonView.tsx:34-103`).

## E. Architecture comparison

| Option | Time | Reuses our verified work | Main risk | Verdict |
|---|---:|---|---|---|
| A — Extend Coursera DL GUI | 27–46 weeks | Very little | Rebuilding the entire learning layer on a metadata-discarding model | Not recommended |
| B — Continue our platform | 2–6 weeks (+4–8 if native shell added later) | Almost all | Packaging/optional native distribution gap | **Recommended** |
| C — Hybrid Tauri + Python sidecar | 16–32 weeks (Python engine) / 31–52 (Rust engine) | Good if Python stays the engine | Sidecar packaging, permissions, single-writer DB boundary; no requested benefit yet | Defer unless native desktop becomes mandatory |

Detailed estimates and assumptions are in `coursera-offline-architecture-options.md`.

## F. Development effort by area (for the recommended Option B)

| Area | Work included | Estimate |
|---|---|---:|
| Frontend | Per-file progress detail on Downloads page; pacing controls in Settings; improve login guidance UI | 1–2 weeks |
| Backend integration | Extend existing SSE/download APIs only if new fields are needed | 0–1 week |
| Download engine | Keep current CLI; optionally surface existing flags more completely in `DownloadOptions` | 0–1 week |
| Media processing | None; keep current WhisperX/SRT/MP4/Jellyfin pipeline | 0 |
| Database/persistence | None; current schema already covers course, module, lesson, resource, progress and state | 0 |
| Testing/packaging | Docs + E2E for UI additions; Docker deployment remains separately blocked on NAS credentials | 1–2 weeks |
| Optional native shell | Tauri wrapper/packaging if explicitly approved later | +4–8 weeks |

Assumptions: one senior engineer; no redesign of the downloader or DB; no account/captcha automation; no push/deploy authorization. Estimates are order-of-magnitude and exclude the still-blocked NAS deployment.

## G. Recommended architecture

**Continue Option B.** Concretely:

- Keep `dl_coursera_run.py` and `dl_coursera/` as the authoritative downloader and media processor.
- Keep `offline_platform/backend` (FastAPI + SQLAlchemy + SQLite) as the only writer of course metadata and progress.
- Keep `offline_platform/frontend` as the learner UI; it already implements the Coursera-like experience.
- Adopt upstream **ideas**, not code:
  - clearer embedded-login guidance, while keeping cookies read-only in our settings API;
  - richer per-file download progress in `DownloadsPage.tsx`, fed by the existing SSE endpoint;
  - optional concurrency/delay settings mapped to existing CLI capabilities;
  - later, if requested, a Tauri distribution shell that hosts our web app and optional Python sidecar.
- Do **not** import upstream Rust/React source while the upstream license is GPL-3.0 and ours is MIT. Licensing interpretation is flagged, not resolved; source reuse requires owner/legal review.

Why this is preferable:

- **Development time**: 2–6 weeks versus 16–46 weeks for the alternatives.
- **Code reuse**: preserves the downloader, importer, metadata, viewers, progress, WhisperX and Jellyfin work already tested.
- **Reliability**: avoids replacing a hardened downloader with one that has no timeout/retries.
- **User experience**: preserves the existing full learning loop rather than building a downloader-first UI.
- **Maintainability**: one metadata owner and one download engine.
- **Extensibility**: native packaging can be added later as a distribution layer without changing the learner architecture.

## H. Phased roadmap — NOT to be implemented yet

1. **Phase 0 — decision gate (owner)**: confirm that native desktop installability is not a current requirement; confirm no upstream GPLv3 source will be copied.
2. **Phase 1 — UX parity improvements (1–2 weeks)**: per-file progress display, pacing controls and login guidance in the existing React app; update API only if necessary.
3. **Phase 2 — optional downloader option exposure (0–1 week)**: expose existing verified CLI features through `DownloadOptions` where safe; keep default behavior unchanged.
4. **Phase 3 — verification (1–2 weeks)**: rerun downloader, backend, frontend unit and E2E suites; add tests for new UI fields.
5. **Phase 4 — packaging decision (optional, +4–8 weeks)**: only if approved, prototype a Tauri shell or sidecar that hosts the existing web UI and starts the existing Python CLI; keep archive/appdata outside the bundle directory.
6. **Phase 5 — deployment (separately authorized)**: complete Docker/NAS deployment when credentials are supplied; no push or publish without explicit authorization.

No phase above is authorized by this investigation. This roadmap exists only to sequence future work if the owner approves it.

## I. Answers to the five completion questions

| Question | Answer | Evidence |
|---|---|---|
| Can Coursera DL GUI be extended into a complete offline Coursera learning platform? | Technically yes, but only by rebuilding the metadata, viewer, progress and media layers; not a sensible extension of the current code. | `GUI:src-tauri/src/downloader.rs:32-58`, `960-994`; `GUI:src/components/Layout.tsx:57-79`; no player elements in `GUI:src/` |
| Does its downloader preserve sufficient information to reconstruct the Coursera course experience? | **No.** Hierarchy is fetched then flattened into folder strings; only task titles, URLs, paths and byte/status fields remain. | `GUI:src-tauri/src/downloader.rs:285-353`, `10-20`, `399-449`; `GUI:src/store/useAppStore.ts:289-303` |
| Is its Tauri/React frontend a better foundation than our current offline GUI? | **No for offline learning.** It is a better native downloader shell, but lacks every learner screen and component; our GUI already implements them. | `GUI:src/components/` vs `OURS:offline_platform/frontend/src/pages/` and `.../components/players.tsx` |
| Can we reuse our existing Python downloader, WhisperX processing and metadata generation? | **Yes.** They are implemented, tested and independent of the GUI; Option B keeps them unchanged. | `OURS:dl_coursera_run.py:567-856`; `OURS:dl_coursera/reading_audio.py:404-674`; `OURS:.../models.py:29-181`; `OURS:docs/engineering/TESTING.md:80-95` |
| Which architecture provides the best result with the least unnecessary development? | **Option B — continue our existing platform**, with selective UX ideas from Coursera DL GUI. | Comparison in `coursera-offline-architecture-options.md`; evidence above |

## J. Limitations of this investigation

- Both codebases were inspected statically; upstream was not launched or authenticated, so no runtime performance or live API comparison was performed.
- No GPLv3 legal opinion is given; the licensing issue is flagged for owner/legal review.
- Effort estimates assume one senior engineer and exclude account registration, captcha handling and NAS credentials.
- Jellyfin/Plex/SKYBOX application playback, standalone audio-only E2E and native packaging remain unverified in our own project; these are documented limits, not reasons to switch foundations.
