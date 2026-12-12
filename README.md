[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE.txt)
[![Tests](https://img.shields.io/badge/tests-102%20passing-brightgreen)](test)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)](pyproject.toml)
[![Jellyfin](https://img.shields.io/badge/Jellyfin-NFO%20metadata-00A4DC)](COURSERA_JELLYFIN_NFO_REPORT.md)

# dl_coursera

A Coursera downloader that keeps the course **as an offline archive** and can turn that
archive into a **Jellyfin / Plex / SKYBOX library** with real Coursera metadata, or audit it
to prove nothing is missing.

This repository is an extended fork of [FLZ101/dl_coursera](https://github.com/FLZ101/dl_coursera).
Upstream already downloads lectures, subtitles, readings and quizzes. This fork adds four
subsystems on top of it, all of which work offline against files you already have:

1. **Media library export** — one course becomes one show, modules become seasons, lessons
   become episodes, with stream-copied media and embedded subtitles for Plex/Jellyfin, or
   external subtitles for SKYBOX.
2. **Jellyfin NFO metadata** — `tvshow.nfo`, `season.nfo`, episode `.nfo`, posters, fanart
   and thumbnails generated only from cached Coursera data. Professional Certificates become
   one show whose seasons are the individual courses.
3. **Download completeness audit** — every outline item is classified as `COMPLETE`,
   `PARTIAL`, `MISSING`, `UNSUPPORTED` or `ACCESS-RESTRICTED`, so a silently lost image or
   reading page cannot pass as a finished download.
4. **Offline learning platform** — a local web UI that imports the downloaded archives and
   gives you a course library, video/audio playback with subtitles, sanitized reading pages,
   progress and resume, self-review quizzes and a download manager. It binds to `127.0.0.1`
   and needs no network after import.

> **Install note:** `pip install dl_coursera` installs the upstream package, which does not
> contain these additions. Install this repository (see below) to get them.

## Contents

- [Features](#features)
- [Offline learning platform](#offline-learning-platform)
- [Requirements](#requirements)
- [Install](#install)
- [Quick start](#quick-start)
- [Archive layout](#archive-layout)
- [Media library export](#media-library-export)
- [Jellyfin metadata: NFO and artwork](#jellyfin-metadata-nfo-and-artwork)
- [Professional Certificate mode](#professional-certificate-mode)
- [Reading narration and subtitles](#reading-narration-and-subtitles)
- [Download completeness](#download-completeness)
- [CLI reference](#cli-reference)
- [Case study: a 10-course certificate](#case-study-a-10-course-certificate)
- [Documentation](#documentation)
- [Verification status and limits](#verification-status-and-limits)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [Credits and license](#credits-and-license)

## Features

| Feature | Status | Notes |
|---|---|---|
| Download lectures (video, subtitles, slides) | Yes | Streams are written as `.part` files and renamed only on success |
| Download reading supplements | Yes | HTML is rewritten so images, CSS and JS resolve offline |
| Download reading narration audio | Optional | `--download-reading-audio` |
| Generate external SRT/ASS for narration | Optional | `--generate-audio-subtitles`, requires WhisperX |
| Generate lightweight SKYBOX MP4 | Optional | `--generate-audio-mp4`, requires FFmpeg |
| Download quizzes | Optional | `--quiz` |
| Select subtitle languages | Yes | `--subtitles en,zh-CN` |
| Verify a download item by item | Yes | `--verify-download` or offline `--verify-only` |
| Export to SKYBOX / Plex / Jellyfin | Yes | Read-only export; the archive is never modified |
| Jellyfin NFO + artwork | Yes | Automatic for the `jellyfin` profile |
| Certificate = show, course = season | Yes | `--jellyfin-organization certificate` |
| Incremental re-export | Yes | Unchanged files are reused; differing files are conflicts, not overwrites |

## Offline learning platform

The downloader keeps the archive; the platform turns it into something you can actually study
from — locally, with the network off.

![Course library](docs/screenshots/library.png)

### What it does

| Capability | Status | Notes |
|---|---|---|
| Import downloaded archives | Yes | 35 courses / 122 modules / 1399 lessons imported from `C:\Coursera\Archive`, 0 errors; Coursera-withheld items keep their online position |
| Library and search | Yes | Certificate groups first, course cards with progress, lesson-level search |
| Course and module browsing | Yes | Per-lesson type badges and completion markers |
| Video with subtitles | Yes | Local files, `206` range seeking, SRT converted to WebVTT |
| Audio | Yes | Player plus synchronized transcript; narration inside readings also works |
| Reading renderer | Yes | Sanitized HTML in a sandboxed frame, scripts and remote resources blocked |
| Progress and resume | Yes | Position and completion in SQLite, "Continue learning" from the library |
| Practice quizzes | Self-review | Coursera does not expose answer keys; none are invented |
| Download manager | Yes | Wraps `dl_coursera_run.py`, streams logs, imports on success |
| Offline verification | Yes | E2E test blocks every non-local request and asserts none occurred |

### Start it

From the repository root:

```powershell
cd offline_platform
powershell -ExecutionPolicy Bypass -File .\Start-OfflineCoursera.ps1
```

The launcher checks Python and FastAPI, builds the frontend on first run, serves the API and
the single-page app on `http://127.0.0.1:8000`, and opens the browser. A convenience copy
lives at `C:\Coursera\Start-OfflineCoursera.ps1`. Options: `-Port 8010`, `-NoBrowser`,
`-Rebuild`.

### How it works

1. On first start, the backend imports the configured library root and writes a versioned
   manifest per course.
2. Browsing reads SQLite, never the archive; the archive stays read-only.
3. Media routes stream local files with byte-range support and sanitize readings before they
   reach the browser.
4. Progress is stored per lesson and kept across rescans through a stable lesson key.

### Verification

- 61 backend tests (`python -m unittest discover -s tests -t .`), including a real-archive
  import of `C:\Coursera\Archive\ibm-rag-and-agentic-ai`.
- 8 frontend unit tests (Vitest) and 9 passing Playwright end-to-end tests, 2 intentionally
  skipped.
- `npm run build` (TypeScript + Vite) exits 0.
- Screenshots above are captured from the running UI, not mockups.

### Platform documentation

| Document | Contents |
|---|---|
| [Setup](offline_platform/docs/setup.md) | Prerequisites, launcher, development mode, configuration, reset |
| [Architecture](offline_platform/docs/architecture.md) | Components, data model, import/playback pipeline, security |
| [API](offline_platform/docs/api.md) | Every HTTP endpoint and its status codes |
| [User guide](offline_platform/docs/user-guide.md) | Library, lessons, progress, downloads, settings |
| [Implementation status](offline_platform/docs/implementation-status.md) | Requirement-by-requirement status and honest limits |
| [Testing](offline_platform/docs/testing.md) | Commands and recorded outputs |
| [Known issues](offline_platform/docs/known-issues.md) | Scope boundaries and gaps |
| [Screenshots](offline_platform/docs/screenshots.md) | Full screenshot index with descriptions |

### Honest limits

- Quizzes are self-review only; answer keys are not available offline.
- No Jellyfin/Plex/Emby server or headset playback test was run for the platform.
- The audio player is unit-tested; the current archive has narration inside reading lessons
  rather than standalone audio lessons, so the audio E2E test is skipped.
- The server binds loopback only and has no authentication — do not expose it to a network.


## Requirements

- Python **3.10 or newer** (3.10–3.14 supported).
- **FFmpeg / FFprobe** for MP4 generation, MKV muxing fallback, thumbnails and duration
  checks.
- **MKVToolNix** (`mkvmerge`) optional; preferred over FFmpeg for embedding subtitles.
- **WhisperX** optional; only for generating narration subtitles. Use Python 3.10–3.13 for it.

## Install

```bash
git clone https://github.com/FreemindTrader/dl_coursera.git
cd dl_coursera
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -e .
dl_coursera --version
```

Without installing, every command in this README also works as:

```bash
python dl_coursera_run.py --help
```

## Quick start

### 1. Export your cookies

Sign in to [Coursera](https://www.coursera.org/), then use the **Cookie-Editor** browser
extension to export cookies as a file. The file expires in about two weeks.

![Cookie export](doc/cookies.png)

The cookies are only read locally; no password is stored or sent anywhere.

### 2. Enroll and find the slug

Open the course or specialization page and copy the slug from the address bar. Enroll first,
otherwise paid material returns `ACCESS-RESTRICTED`.

![Enroll](doc/enroll.png)

### 3. Download

```bash
# One course
dl_coursera --cookies cookies.txt --outdir ../Coursera-Archive my-course-slug

# One specialization (every child course)
dl_coursera --cookies cookies.txt --outdir ../Coursera-Archive --spec my-specialization-slug

# With quizzes, narration audio and a completeness audit
dl_coursera --cookies cookies.txt --outdir ../Coursera-Archive \
    --quiz --download-reading-audio --verify-download my-course-slug
```

A `playlist.m3u` is written per course and works in VLC, mpv and similar players.

## Archive layout

The archive mirrors Coursera's hierarchy and keeps numeric prefixes so ordering survives
alphabetical sorting, file managers and any later export:

```
Coursera-Archive/
  ibm-rag-and-agentic-ai/                     # specialization / certificate
    01@develop-generative-ai-applications-get-started/
      01@foundations-of-generative-ai-and-prompt-/
        01@welcome-to-the-course/
          01@course-introduction/
            01@.mp4
            01@.srt
        playlist.m3u
        completeness-report.json
    02@build-rag-applications-get-started/
    resource/                                 # shared CSS/JS/font assets
    .cache/                                   # crawl data and certificate metadata
```

`NN@` prefixes record the real Coursera order. The archive is the authoritative copy: media
export and NFO generation only read it, never rename, move or delete anything inside it.

## Media library export

The exporter is a separate, read-only subsystem. It can run against existing downloads
without cookies or network access, and it never touches the source archive.

```bash
# Preview, then execute, a SKYBOX export of one course
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile skybox --media-output ../Coursera-Media --media-dry-run

python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile skybox --media-output ../Coursera-Media

# Export every downloaded course under an archive root
python dl_coursera_run.py --media-export-only --outdir ../Coursera-Archive \
    --media-profile jellyfin --media-output ../Coursera-Media

# Export automatically after a download
python dl_coursera_run.py --cookies cookies.txt --outdir ../Coursera-Archive \
    --generate-audio-subtitles --generate-audio-mp4 \
    --export-media-library --media-profile jellyfin my-course
```

Profiles:

| Profile | Container | Subtitles | Best for |
|---|---|---|---|
| `skybox` (default) | Original MP4/MKV kept unchanged | External ASS/SRT beside the video; never burned in | VR players that load external subtitle files |
| `plex`, `jellyfin` | MKV, streams copied (no re-encode) | Embedded subtitle tracks via `mkvmerge` or FFmpeg | Plex/Jellyfin libraries |

`--media-embed-subtitles` forces embedding for other profiles. `--media-copy-mode hardlink`
hardlinks media where the filesystem supports it and copies otherwise.

The library layout:

```
Coursera-Media/
  Develop Generative AI Applications Get Started/
    Season 01/
      S01E01 - Course Overview.mkv
      S01E01 - Course Overview.nfo
      S01E01 - Course Overview-thumb.jpg
      S01E02 - About this Optional Lesson.mkv
    Assets/
      S01E01 - Course Overview/
        01@course-overview.html
        01@course-overview.mp3
    tvshow.nfo
    poster.png
    fanart.jpg
    media-library.json
```

* One course is one show, one module is one season, one playable item is one episode.
* Titles and ordering come from `.cache/crawl.json`; without it, numeric `NN@` prefixes and
  directory order are used.
* Supplementary files (HTML, PDF, ZIP, source code) are copied under `Assets/` and stay
  associated with their lesson. HTML keeps its local audio and shared `resource/`
  dependencies; relative links are rewritten only in the copy.
* `--media-season-mode course` puts all lessons of a course into a single season.

### Incremental, safe re-runs

`media-library.json` records course, module, lesson, season, episode, source path, exported
paths, duration, codecs, subtitle languages, profile, status, source fingerprint and
validation result. Passwords and signed Coursera URLs are never written.

An unchanged source is reused, filenames are derived from the plan (not from the existing
directory listing, so they stay stable), and a destination that exists but does not match the
manifest is reported as a **conflict** and left untouched. `--media-replace` is the explicit
opt-in that overwrites. `--media-dry-run` prints the plan and estimated size without writing.

## Jellyfin metadata: NFO and artwork

The `jellyfin` profile writes Jellyfin metadata automatically. A metadata-only run writes
NFO files, artwork and thumbnails but copies or remuxes no media, and needs no Coursera
access:

```bash
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile jellyfin --jellyfin-metadata-only \
    --media-output ../Coursera-Media
```

Generated files:

| File | Contents |
|---|---|
| `tvshow.nfo` | Real course title, description, tagline, partner as studio, `Education` genre, `Coursera`/`Professional Certificate` tags, start date, Coursera course/specialization ID, website |
| `Season NN/season.nfo` | Course title, integer `seasonnumber`, description, Coursera course ID |
| `Season NN/SxxEnn - Title.nfo` | Lesson title, integer `season`/`episode`, real module/course plot, integer runtime in seconds, item ID, lesson URL |
| `poster.png` / `fanart.jpg` | 1200×1200 `promoPhoto` (or 600×600 certificate logo), landscape when Coursera publishes one |
| `Season NN/poster.jpg` | Course-level poster reused as the season poster |
| `SxxEnn - Title-thumb.jpg` | 1280×720 frame extracted with FFmpeg, or reused from the archive in metadata-only mode |

Rules that matter:

* Metadata comes **only** from cached Coursera crawl/certificate JSON — never from a language
  model. Missing fields are omitted, not invented.
* NFO is written with `xml.etree.ElementTree`, so text is escaped, and `season`, `episode`,
  `runtime`, `seasonnumber` and `year` are coerced with `int()`.
* `uniqueid type="coursera"` carries the real Coursera ID.
* Artwork is copied byte-for-byte. A destination with different bytes is a conflict.
* The 200×50 `brandingImage` is rejected as a poster; the 1200×1200 `promoPhoto` is used.
  A large square image is also accepted as a backdrop when Coursera provides no landscape
  image. WebP dimensions are parsed without Pillow.
* `--jellyfin-artwork off` uses only artwork that is already cached, for fully offline runs.
* Episode plots are usually empty: Coursera's course-material API exposes no per-item
  description. Course and module plots are populated.

Point Jellyfin at the **library root** (`../Coursera-Media`, the folder that contains show
folders), add it as a **Shows** library, and enable local NFO metadata if you do not want
online providers to override it.

## Professional Certificate mode

A Professional Certificate is one show; each course in it is a season.

```bash
# Fetch public certificate metadata once (no cookies or signed URLs are cached)
python dl_coursera_run.py --cookies cookies.txt --outdir ../Coursera-Archive \
    --fetch-certificate ibm-rag-and-agentic-ai

# Download every course of the certificate
python dl_coursera_run.py "ibm-rag-and-agentic-ai" --spec \
    --cookies cookies.txt --outdir ../Coursera-Archive \
    --download-reading-audio --verify-download

# Export one Jellyfin show, one season per course
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/ibm-rag-and-agentic-ai \
    --jellyfin-organization certificate \
    --media-profile jellyfin \
    --media-output ../Coursera-Jellyfin
```

Season numbers follow the certificate's `courseIds` order. If a course is missing, its season
number stays reserved and later courses keep their place instead of silently shifting up.
`--jellyfin-organization course` (the default) keeps the ordinary course/module layout.

## Reading narration and subtitles

All narration options are off by default, so existing downloads are unchanged.

```bash
# Narration audio only
dl_coursera --cookies cookies.txt --outdir output --download-reading-audio slug

# Narration plus external subtitles (WhisperX required)
dl_coursera --cookies cookies.txt --outdir output --generate-audio-subtitles slug

# Narration plus a SKYBOX playback MP4 (FFmpeg required)
dl_coursera --cookies cookies.txt --outdir output --generate-audio-mp4 slug
```

`--generate-audio-subtitles` and `--generate-audio-mp4` imply `--download-reading-audio`.
Subtitles preserve every word: alignment confidence never deletes text, and every cue time
comes from a real word timing. When a sentence cannot be aligned reliably, its words are
listed as unresolved in `<basename>.subtitle-report.json` instead of being given guessed
timings. Cues split at clause punctuation into at most two lines of about 40 characters, keep
a safe bottom margin, and last at most about 7 seconds. Subtitles stay external — they are
never burned into the MP4.

Related files share one sanitized basename beside the HTML:

```
01@Course Overview.html
01@Course Overview.mp3
01@Course Overview.mp4
01@Course Overview.ass
01@Course Overview.srt
01@Course Overview.subtitle-report.json
```

The MP4 is a 640×360 H.264 stream at 25 fps with the narration audio copied into the
container, so its duration matches the audio exactly; AAC is used only when the source cannot
be stream-copied. Install WhisperX with `pip install whisperx` (or `pip install "whisperx[fast]"`)
in a Python 3.10–3.13 environment; CPU fallback is automatic. WhisperX may also need
`python -m nltk.downloader punkt_tab`.

## Download completeness

A reading page is useless offline when its HTML exists but an image, table, narration audio or
shared `resource/` file is missing. Asset filenames are sanitized and uniquified per download
folder, so the names printed in the HTML always match the files on disk. Every file is written
to `<file>.part` and renamed only after a successful transfer; a task that still fails makes
the command exit non-zero instead of printing `Done :-)`.

```bash
# Download and audit in one run
dl_coursera --cookies cookies.txt --outdir output --download-reading-audio \
    --verify-download slug

# Audit an existing download without cookies or network access
dl_coursera --verify-only --outdir output slug

# Audit a specialization / certificate archive offline
dl_coursera --verify-only --spec --outdir ../Coursera-Archive ibm-rag-and-agentic-ai
```

`--verify-only` needs no cookies. With `--cookies` the audit reads the live outline, which
also lists item types that are never downloaded; without cookies it uses `.cache/crawl.json`,
which records the items the crawler skipped. A `--spec` archive keeps one crawl cache at the
certificate root, and the audit maps it to the numbered child course directories.

The report has one entry per outline item: module, lesson, position, type, title,
`online_available`, `download_status`, `verification_result`, expected and actual files,
missing assets, failure reason, and content counts (text characters, images, tables, lists,
code, local references).

| Status | Meaning |
|---|---|
| `COMPLETE` | The item's output exists and every local reference resolves |
| `PARTIAL` | The item exists but an asset or reference is missing |
| `MISSING` | A supported item was not downloaded at all |
| `UNSUPPORTED` | The item type is not downloadable (for example `ungradedLti`, `coach`, or a quiz without `--quiz`) |
| `ACCESS-RESTRICTED` | The item is locked for this account or only hosted externally |
| `NOT-APPLICABLE` | Reserved for items that produce no local output |

Unsupported, locked and skipped items keep their title, type and reason in the report, so they
can still be found on Coursera; nothing is silently dropped.

## CLI reference

```
usage: dl_coursera_run.py [-h] [--cookies FILE] [--outdir DIR] [--spec] [--quiz]
                          [--subtitles LANGS] [--download-reading-audio]
                          [--generate-audio-subtitles] [--generate-audio-mp4]
                          [--alignment-device {auto,cpu,cuda}]
                          [--alignment-language CODE] [--alignment-model NAME]
                          [--export-media-library] [--media-export-only]
                          [--media-source PATH] [--media-profile {jellyfin,plex,skybox}]
                          [--media-output PATH] [--media-dry-run]
                          [--media-copy-mode {copy,hardlink}] [--media-embed-subtitles]
                          [--media-season-mode {module,course}] [--media-replace]
                          [--generate-jellyfin-nfo]
                          [--jellyfin-organization {course,certificate}]
                          [--jellyfin-metadata-only] [--jellyfin-artwork {auto,off}]
                          [--fetch-certificate] [--verify-download] [--verify-only]
                          [--completeness-report PATH] [--version] [slug]
```

| Option | Purpose |
|---|---|
| `--cookies FILE` | Cookies exported from a signed-in browser |
| `--outdir DIR` | Output directory; default is the current directory |
| `--spec` | Treat the positional slug as a specialization/certificate |
| `--quiz` | Include quizzes |
| `--subtitles en,zh-CN` | Comma-separated subtitle languages, no spaces |
| `--download-reading-audio` | Download narration audio for readings |
| `--generate-audio-subtitles` | Generate SRT/ASS by forced alignment (WhisperX) |
| `--generate-audio-mp4` | Package narration into a lightweight MP4 (FFmpeg) |
| `--alignment-device`, `--alignment-language`, `--alignment-model` | Forced-alignment tuning |
| `--verify-download` | Audit after downloading; non-zero exit on gaps |
| `--verify-only` | Audit an existing download offline |
| `--completeness-report PATH` | Report file, or a directory with `--spec` |
| `--media-export-only` | Export existing downloads without authentication |
| `--export-media-library` | Export after a normal download |
| `--media-source PATH` | Archive directory to export |
| `--media-profile` | `skybox` (default), `plex`, `jellyfin` |
| `--media-output PATH` | Media library root; default `<outdir>/Coursera-Media` |
| `--media-dry-run` | Print the plan without writing |
| `--media-copy-mode` | `copy` (default) or `hardlink` |
| `--media-embed-subtitles` | Force subtitle embedding into MKV |
| `--media-season-mode` | One season per module (default) or per course |
| `--media-replace` | Overwrite conflicting destinations |
| `--generate-jellyfin-nfo` | Explicitly request NFO generation |
| `--jellyfin-organization` | `course` (default) or `certificate` |
| `--jellyfin-metadata-only` | Write only NFO, artwork and thumbnails |
| `--jellyfin-artwork` | `auto` (default) or `off` for cached-only artwork |
| `--fetch-certificate` | Cache Professional Certificate metadata and exit |

![CLI run](doc/run.png)

## Case study: a 10-course certificate

`COURSERA_IBM_CERTIFICATE_REPORT.md` documents a real end-to-end run of the IBM RAG and
Agentic AI Professional Certificate:

| Stage | Result |
|---|---|
| Download | 358 tasks, exit 0, `1 h 9 m 34 s`, 3.84 GiB |
| Archive | 110 MP4, 110 SRT, 110 HTML, 86 MP3, 52 PNG across 10 courses |
| Audit | 418 items: 220 `COMPLETE`, 0 `PARTIAL`, 0 `MISSING`, 42 `UNSUPPORTED`, 156 `ACCESS-RESTRICTED` |
| Export | 110 episodes, 10 seasons, 121 NFO, 110 thumbnails, 0 conflicts |
| Verification | `ok=True`, 0 errors, 1 informational warning; 110/110 MKVs H.264 + AAC + SubRip |

The single warning is a subtitle cue that ends 0.761 s past the video/audio end in one
episode; packet counts and media timestamps are identical to the source, so no content is
missing. The run is the largest evidence set behind this fork, not a synthetic benchmark.

## Documentation

| Document | Contents |
|---|---|
| [DEVELOPMENT.md](DEVELOPMENT.md) | Architecture, module map, extension points |
| [COURSERA_JELLYFIN_NFO_REPORT.md](COURSERA_JELLYFIN_NFO_REPORT.md) | NFO field mapping, artwork rules, real sample |
| [COURSERA_IBM_CERTIFICATE_REPORT.md](COURSERA_IBM_CERTIFICATE_REPORT.md) | Certificate download, audit and Jellyfin verification |
| [COURSERA_MEDIA_LIBRARY_INTEGRATION.md](COURSERA_MEDIA_LIBRARY_INTEGRATION.md) | Design and validation of the media exporter |
| [COURSERA_COMPLETENESS_REPORT.md](COURSERA_COMPLETENESS_REPORT.md) | What the completeness audit checks |
| [COURSERA_SUBTITLE_QUALITY_REPORT.md](COURSERA_SUBTITLE_QUALITY_REPORT.md) | Subtitle alignment quality evidence |
| [COURSERA_AUDIO_LIVE_INVESTIGATION.md](COURSERA_AUDIO_LIVE_INVESTIGATION.md) | Coursera narration API investigation |
| [AUDIO_ONLY_INVESTIGATION.md](AUDIO_ONLY_INVESTIGATION.md) | Audio-only material handling |
| [COURSERA_NATIVE_AUDIO_SYNC_INVESTIGATION.md](COURSERA_NATIVE_AUDIO_SYNC_INVESTIGATION.md) | Native audio timing investigation |
| [COURSERA_SECOND_AUDIO_VALIDATION.md](COURSERA_SECOND_AUDIO_VALIDATION.md) | Second audio validation run |
| [offline_platform/docs](offline_platform/docs) | Offline learning platform: setup, architecture, API, user guide, status, testing |
| [docs/engineering](docs/engineering) | Decisions, known issues, testing evidence, task state |

## Verification status and limits

Verified locally:

- 102 unit tests (`python -m unittest discover -s test -t .`, `OK (skipped=2)`) and a clean
  `compileall`.
- Real downloads, a 110-episode certificate archive, and FFprobe checks on every exported MKV.
- NFO structure, season/episode numbering, Coursera IDs, poster/fanart/thumbnail dimensions
  and incremental re-runs with zero writes when nothing changed.

Not verified:

- **Jellyfin/Plex/Emby server scans and playback** — no server was available; validation is
  structural (NFO parsing, FFprobe, file pairing, image dimensions).
- **SKYBOX headset playback** — the MP4/ASS/SRT output is standard, but a headset test has not
  been done.
- Quizzes are only present when `--quiz` is used; otherwise they are reported as
  `UNSUPPORTED`, and locked items remain `ACCESS-RESTRICTED` because Coursera does not serve
  them to this account.
- Generated narration subtitles carry no language code and are embedded as `und`.
- Cross-page HTML links are not exported; only direct dependencies of each page are copied.

## Troubleshooting

1. Check your network.
2. Make sure you are enrolled in the course or specialization.
3. Cookies expire in about two weeks — export a fresh file.
4. Upgrade to the latest commit of this repository.
5. Delete `<output-directory>/<slug>/.cache` and retry to force a fresh crawl.
6. If math symbols or images do not render in downloaded HTML, the browser may be opening the
   file through a Flatpak sandbox path such as `file:///run/user/1000/doc/...`. Open it with a
   non-Flatpak browser, or drag the directory containing `resource/` into the browser window.
7. Open an issue at [FreemindTrader/dl_coursera/issues](https://github.com/FreemindTrader/dl_coursera/issues)
   with the command you ran and `<output-directory>/<slug>/.cache/main.log` when it exists.

## Development

```bash
pip install -e .
python -m unittest discover -s test -t .
python -m compileall -q dl_coursera dl_coursera_run.py
```

The test suite is standard-library `unittest`, so no extra test runner is needed. CI workflows
for tests, Nuitka builds and publishing are in `.github/workflows/`.

Layout:

```
dl_coursera/                 crawler, downloader, completeness audit, certificate metadata
dl_coursera/media_export/    read-only export: organizer, profiles, muxer, subtitles,
                             jellyfin NFO, artwork, manifest, validator
dl_coursera_run.py           CLI entry point
test/                        unittest suite (102 tests)
docs/engineering/            decisions, known issues, testing and task state
```

## Credits and license

Built on [FLZ101/dl_coursera](https://github.com/FLZ101/dl_coursera) (MIT). The media
organizer was inspired by the documented behaviour of
[Joonas12334/coursera-dl-plex-importer](https://github.com/Joonas12334/coursera-dl-plex-importer);
that repository has no license file, so no code was reused and the implementation is
independent.

Released under the [MIT License](LICENSE.txt).
