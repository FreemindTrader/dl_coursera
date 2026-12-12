# Testing and recorded evidence

All commands were executed on this workstation on 2026-12-12. Numbers below are actual
outputs, not estimates.

## Environment

| Item | Value |
|---|---|
| Python | 3.12.14, `C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe` |
| Node / npm | 24.18.0 / 12.0.1 |
| Playwright browser | Microsoft Edge (`msedge` channel) |
| Real archive | `C:\Coursera\Archive` |

## Backend

```powershell
cd offline_platform\backend
& "C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe" -m unittest discover -s tests -t .
```

```
Ran 61 tests in 1.903s

OK
```

The suite includes API, importer, media, progress, settings and download-service tests, plus
`test_real_archive.py`, which imports `C:\Coursera\Archive\ibm-rag-and-agentic-ai` and asserts
10 courses in order, 220 lessons (110 video / 110 reading), the real collection title,
artwork, and subtitles on every video.

Tests run against a temporary data directory. `tests/support.py` asserts the resolved data dir
is temporary and raises if not, so a test run cannot rewrite the real library database.

## Frontend unit tests

```powershell
cd offline_platform\frontend
npm test
```

```
Test Files  2 passed (2)
     Tests  8 passed (8)
```

Covers the progress bar clamp, lesson type badges, course card content/fallback, the video
player and the audio transcript parsing. The earlier `ProgressBar` failure was a wrong test
selector (`div > div` matched the outer track, not the fill); the component clamp was already
correct.

## Production build

```powershell
npm run build
```

```
tsc --noEmit && vite build
✓ 96 modules transformed.
dist/assets/index-B0a2ZqWu.js   352.15 kB │ gzip: 108.36 kB
✓ built in 3.26s
```

Type-check and build both exit `0`.

## End-to-end

```powershell
cd offline_platform\frontend
$env:OFFLINE_PLATFORM_PYTHON = "C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe"
npx playwright test
```

```
9 passed, 2 skipped
```

Passing:

1. core learning with every non-local request blocked (asserts `blocked == []`)
2. library lists the certificate and individual courses
3. search finds a lesson by title
4. course overview opens from the library
5. video lesson plays local media with subtitles and persists completion
6. reading lesson renders sanitized content in a sandboxed frame
7. lesson navigation moves to the next lesson
8. download manager validates URLs without starting a download
9. settings page exposes local paths without cookie contents

Skipped by design:

- `capture reference screenshots` — runs only with `CAPTURE_SCREENSHOTS=1`;
- `audio lesson or narration is playable` — the imported certificate has no standalone
  audio-only lesson.

The backend is started automatically by Playwright (`uvicorn` on `127.0.0.1:8000`) and is
reused if already running.

## Media checks

| Check | Result |
|---|---|
| Range request `/api/library/resources/{id}/file` with `bytes=0-3` | `206`, `Content-Range: bytes 0-3/32` |
| SRT → WebVTT | Served as `text/vtt`; cues parsed in the player |
| Reading sanitization | Scripts/remote URLs stripped; CSP `default-src 'none'` |
| Asset traversal | Rejected |
| Artwork outside library roots | `403` |

## Launcher

```powershell
.\Start-OfflineCoursera.ps1 -Port 8011 -NoBrowser
curl http://127.0.0.1:8011/api/health
```

```json
{"status":"ok","version":"0.1.0","database":true,"library_root":"C:\\Coursera","library_root_exists":true,"courses":29,"lessons":897}
```

## Library import totals

`POST /api/library/rescan` against the real archive:

```
courses=29 modules=104 lessons=897 resources=1535
```

Groups: `IBM RAG and Agentic AI` (10 courses), `IBM Generative AI Engineering` (16 courses),
3 standalone courses. Errors: none.

## Screenshots

Captured from the running UI with `CAPTURE_SCREENSHOTS=1 npx playwright test
screenshots.spec.ts`; see [screenshots.md](screenshots.md).
