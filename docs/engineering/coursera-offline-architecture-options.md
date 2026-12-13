# Offline Coursera platform — architectural options

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/offline-learning-platform` · HEAD: `a8ae47e`
Upstream comparison: `courseradl/coursera-dl-gui` commit `6392631`
Date: 2026-12-13 · Investigation and evaluation only; no implementation changed.

This document evaluates three options against one objective: **a complete offline Coursera learning experience**, not another downloader. Evidence labels and path aliases are defined in `coursera-dl-gui-feature-comparison.md`.

## 1. Option A — Extend Coursera DL GUI

### Proposed shape

Keep the Tauri 2 shell, React frontend and Rust command layer; add an offline library, course/syllabus navigation, lesson viewer, video/audio player, subtitle synchronization, reading renderer, progress database and metadata importer.

### What already helps

- Tauri command/event plumbing and Zustand state are working (`GUI:src-tauri/src/lib.rs:14-19`, `507-523`; `GUI:src/components/Layout.tsx:33-55`).
- React component library and download UI are polished (`GUI:src/components/`; `GUI:package.json:13-44`).
- Native login and cookie handling are better than our current UX (`GUI:src-tauri/src/lib.rs:53-210`; `GUI:src-tauri/src/auth.rs:103-177`).
- File-level resume and progress events already exist (`GUI:src-tauri/src/downloader.rs:483-848`).

### What must be built from zero

| Missing layer | Why it is not a small extension | Evidence |
|---|---|---|
| Course metadata database | No DB dependency; `CourseManifest` is a flat task list and is in-memory; `downloads_db.json` has aggregates only | `GUI:src-tauri/Cargo.toml:16-35`; `GUI:src-tauri/src/downloader.rs:32-58`, `960-994`; `GUI:src/store/useAppStore.ts:289-303` |
| Structured importer | No module/lesson/item persistence; on relaunch it scans folders and fuzzy-matches slugs | `GUI:src-tauri/src/downloader.rs:1133-1344` |
| Viewers | No `<video>`, `<audio>`, subtitle track, reading iframe or resource renderer in `src/` | Grep over `GUI:src/`; `GUI:src/components/Layout.tsx:57-79` |
| Local progress model | `EnrolledCourse.progress` is hard-coded `None`; all “resume” means file download | `GUI:src-tauri/src/client.rs:297`; `GUI:src/components/DownloadsView.tsx:536` |
| Download breadth | No audio-only, PDFs, supplementary assets, quizzes, no non-English subtitles, no local asset rewriting | `GUI:src-tauri/src/downloader.rs:333`, `369`, `437-465`, `416-432` |
| Media processing | No WhisperX, subtitle generation, MP4 packaging or Jellyfin NFO | No Rust/JS dependency or code path found |
| Security model for reading | No sanitizer/CSP equivalent | `OURS:offline_platform/backend/app/services/reading.py:53-134` is the working reference |

### Effort estimate (Option A)

Assumptions: 1 senior full-stack engineer, Tauri/Rust and React experienced; no reuse of our Python code except as an external process; estimates are order-of-magnitude, not a delivery commitment.

| Area | Estimate | Uncertainty |
|---|---|---|
| Frontend (library, course/home, syllabus, lesson viewer, navigation, progress UI) | 8–14 weeks | High: every screen is new; upstream components are downloader-specific |
| Rust backend (DB, models, importer, metadata schema, APIs, offline asset serving) | 6–10 weeks | High: no existing DB or structured metadata |
| Download engine changes (audio, assets, quizzes, subtitle languages, asset rewriting) | 5–9 weeks | Medium-high: would reimplement verified Python behavior |
| Media processing (WhisperX, SRT/ASS, MP4, Jellyfin) | 5–8 weeks | High: Python ecosystem must be integrated or rewritten |
| Testing and packaging | 3–5 weeks | Medium: upstream has no test suite in the clone |
| **Total** | **27–46 weeks** | Broad range reflects rebuilding a working platform |

### Verdict

Option A means rebuilding most of our platform inside a codebase whose data model was designed to discard the required information. It is only rational if native desktop distribution becomes a hard product requirement *and* the team accepts reimplementing and re-verifying our downloader/media pipeline.

## 2. Option B — Continue our existing platform

### Proposed shape

Keep the Python downloader, FastAPI backend, SQLite metadata model, React learner, WhisperX and Jellyfin exporters. Adopt selected upstream ideas without importing its code: embedded-login UX, per-file download feedback, pacing controls and optional native packaging later.

### Already implemented and verified

- Downloader: full crawl, quizzes, subtitles, reading audio, long paths, skip-existing, signed HTML repair, completeness audit (`OURS:dl_coursera_run.py:10-12`, `105-182`, `337-406`, `409-537`; `OURS:dl_coursera/Downloader.py:69-120`).
- Offline learner: library, course page, module/lesson navigation, video/audio/readers, progress, self-review quizzes (`OURS:offline_platform/frontend/src/pages/{LibraryPage,CoursePage,LearnPage}.tsx`; `OURS:.../components/{players,LessonView}.tsx`).
- Metadata and importer with withheld-item ordering (`OURS:offline_platform/backend/app/models.py:29-181`; `OURS:.../services/importer.py:340-514`, `566-675`).
- Media processing and export (`OURS:dl_coursera/reading_audio.py:404-674`; `OURS:dl_coursera/media_export/jellyfin.py:82-219`).
- Test evidence: 109 downloader tests OK (2 skipped), 67 backend tests OK in isolated env, 12 frontend unit tests and 11 E2E passed / 2 skipped (`OURS:docs/engineering/TESTING.md:80-95`; `OURS:offline_platform/frontend/test-results/.last-run.json`).

### Effort estimate (Option B)

| Area | Estimate | Uncertainties |
|---|---|---|
| Frontend polish (per-file progress detail, optional login-window-style guidance, pacing controls) | 1–2 weeks | UI-only; no data model change |
| Backend integration | 0–1 week | SSE and job APIs already exist (`OURS:.../routes_downloads.py:37-106`) |
| Download engine changes | 0–1 week for ideas; 1–2 weeks if embedded-login cookie capture is automated | Cookie capture needs browser/webview source we do not currently own |
| Media processing | 0 | Already implemented |
| Testing and packaging | 1–2 weeks for docs/E2E; 2–4 weeks if native Tauri packaging is added later | Docker deployment still blocked on NAS credentials |
| **Total** | **2–6 weeks** for learning-platform improvements; **+4–8 weeks** for optional native shell | Native packaging is a separate product decision |

### Verdict

Option B preserves every verified capability and spends effort only on real gaps. It is the lowest-risk and shortest path to the stated objective.

## 3. Option C — Hybrid: Tauri/React shell + our Python services

### Proposed shape

A Tauri desktop app owns the window and generic UI; a packaged Python sidecar runs our downloader, importer and media processing; both read one local course database and archive root; Rust provides thin commands for lifecycle and path normalization.

### Technical feasibility — SOURCE/DOCVERIFIED

- Tauri 2 supports `bundle.externalBin` sidecars; official docs explicitly cite Python CLI applications and PyInstaller bundles as common use cases. Binaries need a host target-triple suffix, e.g. `sidecar-x86_64-pc-windows-msvc.exe` (Tauri docs, `v2.tauri.app/develop/sidecar/`).
- Rust starts sidecars via `app.shell().sidecar(name).spawn()` and consumes `CommandEvent::{Stdout,Stderr}`; events can be re-emitted to the frontend (`tauri_plugin_shell::process::CommandEvent` example in the same docs).
- JavaScript can call `Command.sidecar(name, args)` only with `shell:allow-spawn` or `shell:allow-execute` permissions and explicit argument validators in `capabilities/default.json`.
- Upstream has `tauri-plugin-shell` declared (`GUI:src-tauri/Cargo.toml:22`) but **no `externalBin` entry** (`GUI:src-tauri/tauri.conf.json:27-38`). Hybrid work starts from a clean configuration, not from an existing sidecar.
- Our backend is an HTTP service (`OURS:offline_platform/backend/app/main.py:51-103`) and our downloader is a CLI (`OURS:dl_coursera_run.py:567-856`), so either a sidecar CLI or sidecar-hosted API server is technically possible.

### Integration questions

| Question | Answer with evidence |
|---|---|
| Can Tauri invoke our Python downloader? | Yes, through a packaged sidecar or by starting the FastAPI service. Tauri permissions must allow spawn/execute and validated args (Tauri sidecar docs). No code in either repo implements this today. |
| Can Python run as a managed sidecar? | Yes, but PyInstaller/equivalent must bundle `dl_coursera`, FastAPI/SQLAlchemy deps, and optional WhisperX is too large for a default bundle; it should stay opt-in (WhisperX is deliberately not a core dependency in `OURS:pyproject.toml:36-42`). |
| How does the frontend receive progress? | Best path: keep our existing SSE endpoint (`OURS:.../routes_downloads.py:58-78`) and have the webview fetch it; alternatively pipe sidecar stdout into a Tauri `download_progress` event (upstream pattern at `GUI:src-tauri/src/downloader.rs:60-71`; `GUI:src/components/Layout.tsx:33-55`). Do not implement both. |
| Can both systems share a course metadata database? | Technically yes via SQLite, but ownership must be single-writer. Our schema and migration are Python/SQLAlchemy-owned (`OURS:.../models.py`, `database.py:16-45`); writing the same tables from Rust would duplicate the importer and break invariants. Rust should call Python APIs/commands, not write tables directly. |
| How should paths and course IDs be normalized? | Reuse our existing `local_dir` unique key and stable lesson keys (`OURS:.../models.py:39`, `89`), the manifest relative-path validator (`OURS:.../services/manifest.py:19-29`) and `resolve_within` containment (`OURS:.../security.py:16-33`). Upstream's fuzzy folder matching (`GUI:.../downloader.rs:1225-1234`) is weaker and should not be adopted. |
| Can it operate fully offline after downloading? | Yes, provided archive roots and DB are local and no external API is called by the UI. Our E2E suite already blocks non-local requests (`OURS:offline_platform/frontend/e2e/offline.spec.ts`). |
| How should Python dependencies and WhisperX be packaged? | Core downloader/backend in one sidecar bundle; WhisperX as an optional external tool/venv with lazy import and install hint (`OURS:dl_coursera/reading_audio.py:425-431`). Bundling it by default would greatly increase installer size and platform complexity. |
| How should updates preserve downloaded content? | Keep archive and app data outside the bundle directory, mirroring our env-driven roots (`OURS:.../config.py:23-35`) and Docker volumes (`OURS:offline_platform/docker/docker-compose.yml`). Never store `local_dir` content inside the updatable app folder. |
| Does the Rust downloader provide meaningful advantages? | Not for our task. It is narrower (lecture + English SRT + raw HTML), lacks our audit/audio/assets/quizzes, has no timeout/retries, and would have to be replaced by the Python sidecar anyway. Keeping it would add two download engines, not a benefit. |

### Effort estimate (Option C)

| Area | Estimate | Uncertainty |
|---|---|---|
| Frontend port/adaptation to Tauri | 3–6 weeks | Medium: our React pages can be reused, but routing/data layer must move to Tauri IPC or continue over localhost |
| Rust shell/commands/sidecar lifecycle | 3–5 weeks | Medium: straightforward Tauri work, new to this repository |
| Python sidecar packaging (core + backend + optional WhisperX) | 4–8 weeks | High on Windows/macOS signing and WhisperX size |
| Download engine changes | 0–2 weeks if Python remains the engine; 15–25 weeks if Rust replaces it | High only in the replacement branch |
| Media processing | 0–2 weeks to expose existing CLI as sidecar commands | Low-medium |
| Database/path normalization | 2–4 weeks to enforce single-writer API boundary | Medium |
| Testing/packaging/updates | 4–7 weeks | Medium-high: installer + E2E + upgrade preservation |
| **Total** | **16–32 weeks** (Python engine) or **31–52 weeks** (Rust engine replacement) | Materially higher than Option B |

### Measured benefit required to justify Option C

A hybrid is justified only if **native desktop distribution** produces measurable value that the current browser/server deployment cannot: e.g., one-click installer on Windows without Python/Node prerequisites, OS file-association/deep links, or background tray operation. None of those is currently requested. Until one is, Option C pays 16–32 weeks for packaging rather than learning capability.

## 4. Risk comparison

| Risk | Option A | Option B | Option C |
|---|---|---|---|
| Losing verified capabilities | Very high | None | Low if Python remains engine; high if Rust replaces it |
| GPLv3/source-distribution exposure | High if upstream code is copied | None | Medium only if upstream frontend/Rust code is copied; sidecar boundary alone is not a legal cure |
| Data-model rework | Very high | None | Medium (single-writer boundary) |
| Packaging complexity | Low (upstream already bundles) | Medium (browser/server or Docker) | High (sidecar binaries, icons, permissions, updater, signed installers) |
| Time to useful offline learner | 27–46 weeks | 2–6 weeks | 16–32 weeks |

## 5. Comparative verdict

| Criterion | Option A | Option B | Option C |
|---|---|---|---|
| Development time | Poor | **Best** | Poor |
| Existing code reuse | Poor | **Best** | Good |
| Maintainability | Medium after rebuild | **Best** | Medium |
| Download reliability | Regresses initially | **Best** | Good if Python sidecar |
| User experience | Good downloader, weak learner | **Best learner today** | Potentially good, later |
| Long-term extensibility | Requires second platform build | **Best** | Good but heavier |
| Licensing risk | High | **None from this decision** | Medium if upstream code copied |

Option B is the default. Option C should be reopened only if the owner makes native desktop packaging a first-class requirement and accepts the extra effort. Option A is not recommended under the current objective.
