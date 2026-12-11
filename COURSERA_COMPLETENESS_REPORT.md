# Coursera download completeness: investigation, fix and verification

Repository: `FreemindTrader/dl_coursera` · Branch: `fix/complete-coursera-supplements` · Date: 2026-12-11

## Problem

Some supplemental pages downloaded as HTML that opened offline but was unusable: images
were missing, reading narration referenced by the page was absent, or a whole item folder
was empty. The downloader also printed `Done :-)` and exited `0` when download tasks had
failed after all retries.

## What actually happened

1. **The saved validation archive was a partial download by design.** The evidence driver
   `validation_second_lesson/run_second_lesson.py` downloaded only tasks whose filename
   contained `about-this-optional-lesson`, plus one manually selected image. All 17
   supplement HTML files were present because `DLTaskGatherer.gather()` writes HTML as a
   file task regardless of which download tasks are selected, while their audio and images
   were never fetched. This explains the 4 `COMPLETE` / 13 `PARTIAL` saved-archive audit.
2. **The page naming was correct, not broken.** `Helpful Tips for Course Completion`
   rendered `<img src="image.png">`, its asset URL returned HTTP 200 `image/png`
   (288 729 bytes), and after the image was downloaded every local reference resolved. The
   missing image was a download gap, not a wrong path or a Coursera restriction.
3. **Failures were silent.** `DownloaderBuiltin._dl()` wrote directly to the final filename,
   so an interrupted transfer left a truncated asset. `download()` discarded the returned
   failure list, and `main()` always printed `Done :-)` with exit code `0`.
4. **Asset names were not guaranteed to match HTML references.** Original asset names were
   only sanitized in the task gatherer, could contain duplicates within one folder, and
   could lack an extension when the asset name had none. HTML `<img>` also dropped `alt`
   when Coursera supplied one separately.

## Fix

- `markup.sanitize_asset_name()` and `markup.normalize_asset_names()` sanitize names for
  Windows/SMB, add the URL extension when the name has none, and make names unique per
  download folder with a case-insensitive `name (2).ext` suffix. The crawler normalizes
  the assets before `CML.to_html()`, so rendered names equal downloaded names.
- `<img>` conversion keeps `alt`, `width`, `height`, `title` and `class`, and
  percent-encodes the `src`.
- `DownloaderBuiltin` writes `<file>.part` and renames with `os.replace()` only after the
  transfer succeeds; the partial file is deleted on any HTTP or stream error.
- `download()` returns permanently failed tasks; `main()` logs each failed filename and
  exits `1` instead of printing `Done :-)`.
- New `dl_coursera/completeness.py` audits every outline item, and new CLI options:
  `--verify-download`, `--verify-only`, `--completeness-report PATH`.
- The crawler records unsupported, locked and non-downloaded items in
  `course['skippedItems']`, with module/lesson context and a reason, so an offline audit
  still names them instead of dropping them silently.

## Verification

Environment: Windows, Python 3.14.6, FFmpeg 9.0.2. Cookies from
`validation_second_lesson/cookies.txt`, course
`develop-generative-ai-applications-get-started`.

| Command | Result |
|---|---|
| `python -m unittest discover -s test -t .` | `Ran 82 tests in 15.669s` — `OK (skipped=2)` |
| `python -m compileall -q dl_coursera dl_coursera_run.py` | exit 0 |
| `git diff --check` | exit 0 |
| Full authenticated download + audit (see command below) | exit 0 after `9m 56s`; no failed tasks; no `.part` files left |
| Resulting archive | 16/16 MP4, 16/16 SRT, 15/15 MP3, 17/17 HTML, 2/2 PNG, 598 MB |
| Live audit of the result | `items=44 complete=33 partial=0 missing=0 unsupported=8 restricted=3 inventory=live` |
| Offline audit of the same archive, no cookies | identical totals, `inventory=cache` |
| Saved partial archive (`validation_second_lesson/out`) | `items=33 complete=4 partial=13 missing=16`; correctly exposes the spot-download gaps |

Command used for the full run:

```
python dl_coursera_run.py --cookies cookies.txt --outdir validation_coursera_completeness/full-run \
    --download-reading-audio --verify-download develop-generative-ai-applications-get-started
```

### Per-item result for the course

| Type | Status | Count |
|---|---|---|
| lecture | COMPLETE | 16 |
| supplement | COMPLETE | 17 |
| staffGraded | UNSUPPORTED (use `--quiz`) | 3 |
| ungradedAssignment | UNSUPPORTED (use `--quiz`) | 4 |
| coach | UNSUPPORTED (item type not handled) | 1 |
| ungradedLti | ACCESS-RESTRICTED (external lab, no downloadable payload) | 3 |

Every supplement contains real content: text counts range from 34 to 14 626 characters,
and the pages contain 4 tables with header cells (for example `Term`, `Definition`,
`Examples/Use Cases`), up to 9 lists, code blocks, 2 images and the shared KaTeX/jQuery
references. All 17 supplement folders are reported `COMPLETE`, meaning every local
`src`/`href` resolved on disk.

Unsupported and restricted items keep title, type and reason in the report, for example
`Lab: Master Prompt Engineering and LangChain PromptTemplates` (`ungradedLti`,
`external LTI lab; Coursera exposes no downloadable payload`) and
`Graded Quiz: Foundations of Generative AI and Prompt Engineering`
(`staffGraded`, `quiz was not crawled or downloaded (use --quiz)`).

## Evidence

- `validation_coursera_completeness/full-run.log` — complete crawl/download/audit log.
- `validation_coursera_completeness/completeness-report-live.json` — live-inventory report.
- `validation_coursera_completeness/completeness-report-cache.json` — offline report.
- `validation_coursera_completeness/offline-report.json` — report of the old partial
  archive showing the detection of missing audio and images.
- `validation_coursera_completeness/full-run/develop-generative-ai-applications-get-started/`
  — the complete downloaded course (598 MB, outside the repository).

## Limits

- `ungradedLti`, `coach` and locked items cannot be downloaded because Coursera exposes no
  payload; they are reported with a reason instead.
- Quizzes require `--quiz`; the audit lists them as `UNSUPPORTED` with that instruction.
- The CML converter flattens unknown wrapper tags such as `<thead>` and `<var>`: the text
  and table cells are preserved (verified in the rendered tables), but the wrapper element
  and its styling are not recreated.
- A cache written by an older version has no `skippedItems`; use `--cookies` with
  `--verify-only` or run a fresh crawl to list unsupported types offline.
- SKYBOX/Plex/Jellyfin playback and media export are unchanged by this work.
