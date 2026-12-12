# Offline Coursera Platform — documentation

A local-first web application that turns `dl_coursera` archives on this machine into a
browsable, playable course library. It uses only files that are already on disk and binds to
`127.0.0.1`; no request leaves the machine.

| Document | Contents |
|---|---|
| [setup.md](setup.md) | Prerequisites, first run, launcher, configuration, reset |
| [architecture.md](architecture.md) | Components, data model, importer, media pipeline, security |
| [api.md](api.md) | HTTP API reference |
| [user-guide.md](user-guide.md) | Day-to-day use: library, lessons, progress, downloads |
| [implementation-status.md](implementation-status.md) | Requirement-by-requirement status |
| [testing.md](testing.md) | Commands and recorded evidence |
| [known-issues.md](known-issues.md) | Limits and unresolved items |
| [screenshots.md](screenshots.md) | Reference screenshots of the real UI |

## At a glance

- **Library**: 35 courses, 122 modules, 1399 lessons imported from `C:\Coursera\Archive`
  (`IBM RAG and Agentic AI` 10 courses, `IBM Generative AI Engineering` 16 courses,
  `IBM AI Enterprise Workflow` 6 courses, 3 standalone courses). Outline entries Coursera
  withheld appear at their online position and are labelled as unavailable.
- **Playback**: local video with subtitles, audio-only lessons, sanitized readings in a
  sandboxed frame.
- **Progress**: per-lesson position and completion stored in SQLite, resume from the library.
- **Downloads**: wraps the existing `dl_coursera_run.py` CLI, streams job events to the UI.
- **Verification**: 61 backend tests, 8 frontend unit tests, 9 passing Playwright end-to-end
  tests (2 intentionally skipped), production build clean.

Start it with:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-OfflineCoursera.ps1
```
