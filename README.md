<div align="center">

# 🎓 Coursera Offline Platform

**Your courses. Your device. Zero internet.**

A local-first learning platform that turns your Coursera downloads into a private,
Netflix-style course library — real video playback, subtitles, narrated readings, progress
tracking and a beautiful web UI that runs entirely on your machine.

[⭐ Star this repo](https://github.com/FreemindTrader/coursera-offline-platform/stargazers)
if you ever wished you could keep learning on a plane, on a train, or on a bad-connection day.

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE.txt)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![React](https://img.shields.io/badge/frontend-React%2019-61DAFB?logo=react)](offline_platform/frontend)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-00948A?logo=fastapi)](offline_platform/backend)
[![100% Local](https://img.shields.io/badge/network-after%20setup-none-red)](#privacy--legality)
[![Stars](https://img.shields.io/github/stars/FreemindTrader/coursera-offline-platform?style=social)](https://github.com/FreemindTrader/coursera-offline-platform/stargazers)

</div>

---

![Course library](docs/screenshots/library.png)

> 🙏 **Built on the shoulders of giants.** This platform is powered by the
> [dl_coursera](https://github.com/FLZ101/dl_coursera) download engine (MIT) by
> [FLZ101](https://github.com/FLZ101), with the media-library idea inspired by
> [coursera-dl-plex-importer](https://github.com/Joonas12334/coursera-dl-plex-importer).
> And here is the twist: **every line of the platform itself — backend, frontend, tests and
> docs — was written by AI.** See [who built this](#who-built-this--an-ai-built-project).

## Why you'll love it

You paid for the course. Coursera keeps it behind a login, a connection and a browser tab.
**Coursera Offline Platform** gives it back to you:

- ✈️ **Learn anywhere** — airplane mode, road trips, dead-zone weekends. Every lecture,
  reading and subtitle lives on your disk, not on a CDN.
- 📺 **A real learning interface** — not a folder of MP4s. Browse courses the way Coursera
  does: modules, lesson groups, type badges, completion ticks.
- 🔁 **Resume exactly where you stopped** — per-lesson progress and completion are stored in
  SQLite. Close the laptop, come back tomorrow, click **Continue learning**.
- 🚫 **Zero tracking, zero cloud** — the server binds to `127.0.0.1` only. Nothing leaves your
  machine after setup. No account, no telemetry, no ads.
- 🛡️ **Honest by design** — content Coursera locks is shown at its online position and clearly
  labelled, never faked. Quiz questions render for self-review; answer keys are never invented.

## What's inside

| | Feature | What it means for you |
|---|---|---|
| 📚 | **Course library** | Certificate groups, course cards with progress bars, lesson-level search |
| 🎬 | **Video player** | Local MP4 playback with converted subtitles, speed control (0.75×–2×), keyboard seek |
| 🎧 | **Narrated readings** | Reading pages with embedded narration audio and synchronized transcript |
| 📖 | **Safe reading renderer** | Downloaded HTML in a sandboxed iframe — scripts and remote resources blocked |
| ✅ | **Progress & resume** | Position and completion per lesson; course progress bar drives "Continue learning" |
| 🧠 | **Self-review quizzes** | Downloaded quiz questions render like on Coursera — ungraded, no fabricated answers |
| ⬇️ | **Download manager** | Paste a Coursera URL, watch live logs, get automatic import when the download finishes |
| 🕵️ | **Completeness audit** | Every outline item classified (`COMPLETE` / `PARTIAL` / `MISSING` / `UNSUPPORTED` / `ACCESS-RESTRICTED`) so nothing silently disappears |
| 🎞️ | **Media library export** | Export courses as Jellyfin/Plex-style shows: course = season, lesson = episode, with posters and NFO metadata |

## See it in action

| Course overview | Coursera-style lesson groups |
|---|---|
| ![Course overview](docs/screenshots/course-overview.png) | ![Outline](docs/screenshots/ibm-ai-workflow-outline.png) |

| Video with subtitles | Narrated reading |
|---|---|
| ![Video](docs/screenshots/lesson-video.png) | ![Reading](docs/screenshots/ibm-ai-workflow-reading.png) |

More screenshots: [library](docs/screenshots/library.png) ·
[downloads](docs/screenshots/downloads.png) ·
[quiz](docs/screenshots/ibm-ai-workflow-quiz.png) ·
[withheld item](docs/screenshots/ibm-ai-workflow-withheld.png) —
all captured from the running app, not mockups.

## Quick start — three commands from download to binge-learning

> **Prerequisites:** Python 3.10+, [Node.js](https://nodejs.org) 18+ (one-time UI build) and
> Git. Windows is the happy path; macOS/Linux users see
> [the manual setup](offline_platform/docs/setup.md).

```bash
# 1. Get the platform
git clone https://github.com/FreemindTrader/coursera-offline-platform.git
cd coursera-offline-platform
pip install -e .
pip install -r offline_platform/backend/requirements.txt

# 2. Download a course you are enrolled in (cookies expire in ~2 weeks)
dl_coursera --cookies cookies.txt --outdir C:/Coursera/Archive \
  --quiz --download-reading-audio my-course-slug

# 3. Launch your private learning platform
powershell -ExecutionPolicy Bypass -File offline_platform\Start-OfflineCoursera.ps1
```

The launcher builds the web UI the first time, starts the backend on
`http://127.0.0.1:8000` and opens your browser. Click **Scan local Coursera library** and
your archive becomes a course library.

### Getting the cookies

Sign in to [Coursera](https://www.coursera.org/), then use the **Cookie-Editor** browser
extension to export cookies to a file. The cookies are only read locally; no password is
stored or sent anywhere.

![Cookie export](doc/cookies.png)

Open the course or specialization page and copy the slug from the address bar. **Enroll
first** — otherwise paid material is reported `ACCESS-RESTRICTED` instead of downloaded.

![Enroll](doc/enroll.png)

<details>
<summary><b>Downloading a whole specialization (like IBM AI Enterprise Workflow)</b></summary>

```bash
dl_coursera --spec --cookies cookies.txt --outdir C:/Coursera/Archive \
  --quiz --download-reading-audio --verify-download ibm-ai-workflow
```

`--verify-download` audits every outline item against the files on disk and tells you exactly
what Coursera withheld, so "done" means done.
</details>

<details>
<summary><b>macOS / Linux (manual setup)</b></summary>

```bash
cd offline_platform/frontend && npm install && npm run build   # one-time UI build
cd ../backend && python -m uvicorn app.main:app --port 8000    # serve on loopback
```
</details>

<details>
<summary><b>Power-user: the full download engine</b></summary>

The bundled engine is a full-featured Coursera downloader — selective quizzes, subtitle
languages, narration-audio packaging, VR-player MP4s, Jellyfin/Plex export and an offline
completeness audit:

```bash
# Audit an existing download without cookies or network
dl_coursera --verify-only --spec --outdir C:/Coursera/Archive ibm-ai-workflow

# Export as a Jellyfin library (course = season, lesson = episode)
dl_coursera --media-export-only --media-source C:/Coursera/Archive/my-course \
  --media-profile jellyfin --media-output C:/Coursera/Jellyfin
```

Full CLI reference and media-export options: [DEVELOPMENT.md](DEVELOPMENT.md),
[COURSERA_MEDIA_LIBRARY_INTEGRATION.md](COURSERA_MEDIA_LIBRARY_INTEGRATION.md) and
[COURSERA_JELLYFIN_NFO_REPORT.md](COURSERA_JELLYFIN_NFO_REPORT.md).
</details>

## How it works

```
Coursera ──(cookies)──► dl_coursera downloader ──► C:/Coursera/Archive
                                                     │  real files: MP4 · SRT · HTML · MP3
                                                     ▼
                              ┌──────────────────────────────┐
                              │  Offline Platform (127.0.0.1)│
                              │  FastAPI + SQLite + React UI │
                              └──────────────────────────────┘
                                                     │
                                    browse · play · resume · quiz · search
```

The platform **never modifies your archive** — it reads it, indexes it into a local database
and serves it. Delete the database and your downloads are untouched.

### Outline parity you can trust

A rescan rebuilds the library to match the online Coursera outline item-for-item: module
order, lesson containers, item order and availability. Content Coursera did not serve (locked
quizzes, peer reviews, external labs) appears at its online position and is labelled
**Not downloaded** instead of silently vanishing. Verified against two real archives:

- `IBM AI Enterprise Workflow` — 6 courses, 304 outline entries, exact parity
- `IBM RAG and Agentic AI` — 10 courses, 418 outline entries, exact parity

## Privacy & legality

- 🔒 **Cookies are used only to talk to Coursera.** They are never displayed, logged or
  uploaded. All content is stored on your disk.
- 🏠 **Loopback only.** The server binds `127.0.0.1` and has no authentication — do not expose
  the port to a network.
- ⚖️ **For personal offline study of content you have lawful access to.** No DRM is
  circumvented; the downloader uses the same streams your browser plays. Please respect the
  [Coursera Terms of Use](https://www.coursera.org/about/terms) and never redistribute
  downloaded material. All course content remains the property of Coursera and its partners.
- 🧠 **No fabricated content.** Quiz answer keys are not exposed by Coursera, so quizzes run
  in self-review mode. The platform would rather show an honest gap than invent content.

## FAQ

<details>
<summary><b>Do I need to be enrolled?</b></summary>
You need access to whatever you download. Enroll first, otherwise paid material shows up as
<code>ACCESS-RESTRICTED</code> in the audit rather than being downloaded.
</details>

<details>
<summary><b>How long do cookies last?</b></summary>
About two weeks. Re-export with Cookie-Editor when downloads start failing — no password
involved, just your logged-in browser session.
</details>

<details>
<summary><b>Can I watch on my TV or media server?</b></summary>
Yes — export the archive as a Jellyfin/Plex-style library (course = season, lesson = episode)
with posters and NFO metadata. Browser playback is the primary interface; media-server
playback is a bonus.
</details>

<details>
<summary><b>Where is my data?</b></summary>
Downloads live in your archive directory (default <code>C:/Coursera/Archive</code>); platform
state lives in <code>offline_platform/backend/data/platform.db</code>. Both are yours to
move, back up or delete.
</details>

<details>
<summary><b>Something doesn't download?</b></summary>
Check the network, confirm enrollment, export fresh cookies, and delete
<code>&lt;archive&gt;/&lt;slug&gt;/.cache</code> to force a re-crawl. If it still fails, open
an issue with the command you ran and <code>&lt;slug&gt;/.cache/main.log</code> if it exists.
</details>

## Proof, not promises

This project ships with its own test evidence:

- **104 downloader tests** — completeness audit, media export, NFO generation, CLI
- **66 platform tests** — importer parity against real archives, APIs, progress, media
- **12 frontend tests** — grouping, players, quiz rendering
- **End-to-end suite** — blocks every non-local network request and asserts `blocked == []`
- **Real case study** — a complete 10-course Professional Certificate: 358 tasks, 3.84 GiB,
  110 episodes exported, FFprobe-verified ([report](COURSERA_IBM_CERTIFICATE_REPORT.md))

## Documentation

| Document | Contents |
|---|---|
| [Platform docs](offline_platform/docs) | Setup, architecture, API, user guide, status, testing, known issues |
| [DEVELOPMENT.md](DEVELOPMENT.md) | Architecture, module map, extension points |
| [COURSERA_IBM_CERTIFICATE_REPORT.md](COURSERA_IBM_CERTIFICATE_REPORT.md) | End-to-end certificate download, audit and Jellyfin verification |
| [COURSERA_COMPLETENESS_REPORT.md](COURSERA_COMPLETENESS_REPORT.md) | What the completeness audit checks |
| [COURSERA_SUBTITLE_QUALITY_REPORT.md](COURSERA_SUBTITLE_QUALITY_REPORT.md) | Subtitle alignment quality evidence |
| [docs/engineering](docs/engineering) | Decisions, known issues, testing evidence, task state |

## Roadmap

- [ ] Authentication for LAN access
- [ ] Dark mode and keyboard-only navigation
- [ ] Playlist-style continuous playback
- [ ] Linux/macOS launcher scripts
- [ ] Simplified Chinese UI

Contributions are welcome — open an issue or a pull request.

## Who built this — an AI-built project

Here is something you don't see every day: **the entire platform was built by AI agents,
end to end.** Not a snippet, not a helper — the whole thing:

- **GLM** (Z.ai) — designed and implemented the offline learning platform: the FastAPI
  backend, the React frontend, the archive importer, the Coursera-outline parity logic,
  the completeness-audit fixes, 66 backend + 12 frontend tests, the Playwright E2E suite
  and the documentation.
- **DeepSeek** — AI engineering collaboration on the development workflow.

A human product owner set the goals, made the calls and directed the work; the AI agents
wrote the code, ran the tests, captured the screenshots and wrote every page of the docs.
182 automated tests, two real-archive parity proofs and an end-to-end suite that blocks all
non-local network traffic were produced the same way.

We share this openly as a working example of how far AI-assisted engineering has come:
a multi-service product, built and verified by AI, for the benefit of everyone who wants
to keep learning offline. Fork it, read the code, reuse the patterns — that is the point.

## Credits — standing on the shoulders of giants

This project would not exist without:

- **[FLZ101/dl_coursera](https://github.com/FLZ101/dl_coursera)** (MIT) — the original
  Coursera downloader. Its crawler, download engine and archive format are the foundation
  everything here runs on. Thank you. 🙏
- **[Joonas12334/coursera-dl-plex-importer](https://github.com/Joonas12334/coursera-dl-plex-importer)**
  — the documented behaviour that inspired the media-library export (the implementation here
  is independent; no code was reused).
- **[Coursera](https://www.coursera.org)** and its university and industry partners — for the
  courses. If you like this platform, keep learning there; it exists because their content is
  worth keeping.

## License

Released under the [MIT License](LICENSE.txt).

---

<div align="center">

**If this project saved your commute, please ⭐ star it — it helps other learners find it.**

</div>
