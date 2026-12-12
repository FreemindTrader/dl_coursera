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
Ran 66 tests in 2.143s

OK
```

The suite includes API, importer, media, progress, settings and download-service tests, plus
`test_real_archive.py`, which imports `C:\Coursera\Archive\ibm-rag-and-agentic-ai` and asserts
10 courses in order, 418 outline lessons (220 downloaded, 110 video / 110 reading, plus 198
withheld), the real collection title, artwork, and subtitles on every video.
`tests/test_importer.py` also covers Coursera lesson grouping, withheld items, reconstructed
modules/lessons that have no local files, and removal of outline entries that disappear.

Tests run against a temporary data directory. `tests/support.py` asserts the resolved data dir
is temporary and raises if not, so a test run cannot rewrite the real library database.

## Frontend unit tests

```powershell
cd offline_platform\frontend
npm test
```

```
Test Files  4 passed (4)
     Tests  12 passed (12)
```

Covers the progress bar clamp, lesson type badges, course card content/fallback, the video
player, audio transcript parsing, lesson grouping and the quiz/withheld lesson rendering.
`src/test/setup.ts` now runs Testing Library `cleanup` after every test, so multiple renders in
one file cannot leak DOM nodes into the next assertion. The earlier `ProgressBar` failure was a
wrong test selector (`div > div` matched the outer track, not the fill); the component clamp was
already correct.

## Production build

```powershell
npm run build
```

```
tsc --noEmit && vite build
✓ 97 modules transformed.
dist/assets/index-BDEHv3fa.js   353.68 kB │ gzip: 108.78 kB
✓ built in 2.80s
```

Type-check and build both exit `0`.

## End-to-end

```powershell
cd offline_platform\frontend
$env:OFFLINE_PLATFORM_PYTHON = "C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe"
npx playwright test
```

```
11 passed, 2 skipped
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
10. specialization course page keeps Coursera lesson groups and withheld items
11. withheld item explains the gap and offers no completion

Skipped by design:

- `capture reference screenshots` — runs only with `CAPTURE_SCREENSHOTS=1`;
- `audio lesson or narration is playable` — the imported certificate has no standalone
  audio-only lesson.

The backend is started automatically by Playwright (`uvicorn` on `127.0.0.1:8000`) and is
reused if already running.

## Downloader

```powershell
python -m unittest discover -s test -t .
```

```
Ran 104 tests in 18.468s

OK (skipped=2)
```

`test/test_completeness.py` gained two regression tests: repeated item slugs inside one lesson
must audit distinct directories, and cross-page `<a href="page.html#anchor">` links must not be
reported as missing assets. Only real asset attributes (`img`, `video`, `audio`, `source`,
`track`, `link`, `script`, `iframe`, `object`, `embed`, `input`) count as local references.

## Specialization outline parity

`C:\Coursera\Archive\ibm-ai-workflow` was downloaded from
`https://www.coursera.org/organizations/eli-lilly/specializations/ibm-ai-workflow?authProvider=eli-lilly`
with `--spec --quiz --download-reading-audio --verify-download` (444/444 tasks, 45 m 30 s;
exit non-zero because the original audit counted four false PARTIALs, see below).

After the importer and audit fixes, the same archive was re-imported and re-audited without a
new download:

| Course | Outline items | COMPLETE | UNSUPPORTED | ACCESS-RESTRICTED | PARTIAL | MISSING |
|---|---|---|---|---|---|---|
| Business Priorities and Data Ingestion | 56 | 54 | 1 | 1 | 0 | 0 |
| Data Analysis and Hypothesis Testing | 45 | 34 | 0 | 11 | 0 | 0 |
| Feature Engineering and Bias Detection | 48 | 36 | 0 | 12 | 0 | 0 |
| Machine Learning, Visual Recognition and NLP | 57 | 44 | 0 | 13 | 0 | 0 |
| Enterprise Model Deployment | 43 | 35 | 0 | 8 | 0 | 0 |
| AI in Production | 55 | 43 | 0 | 12 | 0 | 0 |

All six reports now return `complete: True`. The platform library has 304 outline entries for
these courses (56 + 45 + 48 + 57 + 43 + 55), matching `.cache/crawl.json`
item-for-item: module order and titles, Coursera lesson groups, item order, and
available/withheld state. Only 7 titles differ, all by collapsed double spaces.

Original failed audit reasons and their resolution:

- `Gathering Data`, `Data Visualization in Python`, `Sampling Techniques` — PARTIAL for
  "missing local asset references". The references were cross-page links
  (`references.html#smote`, `m0-u2-workflow-overview.html#cafe-sherlock`,
  `pandasvisualization`, `matplotlibpyplotinterface`), not assets. Fixed in
  `_content_stats()`.
- `Evaluation Metrics` lecture — PARTIAL for "video file is missing". The lesson contains two
  items with slug `evaluation-metrics`, so the lecture resolved to the supplement's directory.
  The audit now consumes each matching directory once; the lecture's MP4 in
  `04@evaluation-metrics` is found and the item is COMPLETE.
- `Case Study Answer Key Notebook` — UNSUPPORTED by design (ungraded lab not downloaded).
- 57 ACCESS-RESTRICTED items are locked for this account; the platform shows them as
  unavailable at their online position instead of hiding them.

The same reconstruction was checked against `ibm-rag-and-agentic-ai`: 418 outline entries,
exact counts per course, including the capstone's modules 2–4 and 6 lesson-only entries that
exist online but were withheld from the download.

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

Recorded when the launcher was introduced. The same server process now reports
`courses: 35`, `lessons: 1399` after the specialization rescan.

## Library import totals

Rescan against the real archive after adding `ibm-ai-workflow`:

```
courses=35 modules=122 lessons=1399 resources=2063
```

`/api/health` reports the same totals. Groups: `IBM RAG and Agentic AI` (10 courses),
`IBM Generative AI Engineering` (16 courses), `IBM AI Enterprise Workflow` (6 courses),
3 standalone courses. Errors: none.

## Screenshots

Captured from the running UI with `CAPTURE_SCREENSHOTS=1 npx playwright test
screenshots.spec.ts`; see [screenshots.md](screenshots.md).
