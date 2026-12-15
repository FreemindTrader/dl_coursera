<div align="center">

# 🎓 Coursera Offline Platform

**Your courses. Your devices. Zero internet.**

A local-first learning platform that turns your Coursera downloads into a private,
Netflix-style course library — real video playback, subtitles, narrated readings, progress
tracking and a beautiful web UI that runs entirely on your machine. A native **Android
app** syncs selected courses to your phone for fully offline study and syncs your
progress back.

[⭐ Star this repo](https://github.com/FreemindTrader/coursera-offline-platform/stargazers)
if you ever wished you could keep learning on a plane, on a train, or on a bad-connection day.

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE.txt)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![React](https://img.shields.io/badge/frontend-React%2019-61DAFB?logo=react)](offline_platform/frontend)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-00948A?logo=fastapi)](offline_platform/backend)
[![Android](https://img.shields.io/badge/app-Android%20APK-3DDC84?logo=android)](android/README.md)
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
  reading and subtitle lives on your disk, not on a CDN — on your computer **and on your
  phone** with the Android app.
- 📺 **A real learning interface** — not a folder of MP4s. Browse courses the way Coursera
  does: modules, lesson groups, type badges, completion ticks.
- 🔁 **Resume exactly where you stopped** — per-lesson progress and completion are stored in
  SQLite. Close the laptop, come back tomorrow, click **Continue learning**.
- 🚫 **Zero tracking, zero cloud** — no account, no telemetry, no ads. On your LAN no key
  is needed at all; remote access uses a device **private key** instead of a username and
  password (see [LAN vs remote access](#access-model-lan-vs-remote)).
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
| 📱 | **Android companion app** | Native APK (Kotlin + Compose): selective course sync to the phone, offline playback with subtitles, progress synced back; keyless on your LAN, device-key authentication for remote |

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

> Want it available to every device in your home, including the Android app? Skip the
> local launcher and deploy the **Docker installation** on an always-on machine — see
> [Docker installation](#docker-installation--the-always-on-server-as-implemented).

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
                              │  Offline Platform server     │
                              │  FastAPI + SQLite + React UI │
                              └──────────────────────────────┘
                                │                        │
              LAN · no key      │                        │  remote · device private key
              (no username,     │                        │  (signed challenges, no
               no password)     │                        │   username, no password)
                                ▼                        ▼
                  ┌────────────────────────┐   ┌────────────────────────┐
                  │ Browser on your LAN    │   │ Android app (APK)      │
                  │ browse · play · resume │   │ sync courses · offline │
                  │ quiz · search          │   │ playback · sync progress│
                  └────────────────────────┘   └────────────────────────┘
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

## Docker installation — the always-on server (as implemented)

The production deployment runs the whole platform — FastAPI API, built React UI and the
`dl_coursera` downloader — as **one Docker container** on an always-on server (NAS), so
your courses are available to every device on your home network, 24/7. This is exactly
how this project runs in production.

### 1. Prepare the server directories

SSH into the server and create the persistent storage next to the repo clone:

```bash
ssh <nas-admin>@<server-ip>
sudo mkdir -p /volume1/docker/00-Docker/coursera-offline/{library,appdata,src}
cd /volume1/docker/00-Docker/coursera-offline/src
git clone https://github.com/FreemindTrader/coursera-offline-platform.git .
```

| Server directory | Mounted at (container) | Holds |
|---|---|---|
| `…/coursera-offline/library` | `/data/library` | Course archive (`Archive/`), Jellyfin export |
| `…/coursera-offline/appdata` | `/data/app` | SQLite DB (`platform.db`), settings, logs, `CourseraCookies.txt` |

### 2. Copy in your library and cookies

Copy every course/specialization folder of your library root into the `library` share,
and your Coursera cookies into `appdata/CourseraCookies.txt` (the downloader needs them
to fetch new courses). Do **not** copy a workstation `platform.db` into `appdata` — a
fresh container database imports the library automatically on first scan.

### 3. Start the container

```bash
sudo docker compose -f offline_platform/docker/docker-compose.yml up -d --build
sudo docker logs -f coursera-offline-platform
```

The committed compose file wires everything: port `8484:8000`, the two bind mounts,
`COURSERA_LIBRARY_ROOT=/data/library`, `OFFLINE_PLATFORM_DATA=/data/app`,
`COURSERA_COOKIES_PATH=/data/app/CourseraCookies.txt`, device-key authentication
(`OFFLINE_PLATFORM_DEVICE_AUTH=1`) and a `/api/health` healthcheck. New downloads made
from the web UI land in `/data/library/Archive/<slug>` inside the mounted volume.

### 4. Verify

```bash
curl http://<server-ip>:8484/api/health      # {"database": true, ...}
docker ps                                    # STATUS: Up (healthy)
```

Open `http://<server-ip>:8484` from any browser on the LAN — no login, no key needed
(see [Access model](#access-model-lan-vs-remote)).

> 📘 Full NAS walkthrough — directory layout, robocopy examples for moving an existing
> Windows library onto the NAS, and a verification checklist — lives in
> [offline_platform/docker/README.md](offline_platform/docker/README.md).

## Android companion app (APK)

A native Android client (Kotlin + Jetpack Compose + Material 3 + Media3 ExoPlayer)
syncs selected courses from the platform server to your phone for fully offline study —
no Coursera login on the phone, no cookies, ever.

- **Selective sync** — pick individual lessons or whole modules, "Videos only" toggle;
  subtitles are fetched automatically with each video. The whole library is never
  downloaded without your say-so.
- **Robust download engine** — WorkManager queue with per-file cancel/retry/delete,
  HTTP Range resume with validator checks (206 + `If-Range` — no corrupt appends),
  atomic `.part` → final rename, insufficient-space guard. **On your home Wi-Fi/LAN all
  queued files download in parallel at full speed**; the concurrency setting governs
  only cellular/remote transfers.
- **Offline playback** — local MP4 with local VTT subtitles, resume position, 10s seek
  controls, landscape support; readings render offline in a sandboxed WebView with
  JavaScript disabled.
- **Progress round-trip** — progress recorded offline is queued on-device and
  reconciled with the server on reconnect (completion preserved, newer timestamp wins),
  so phone and web stay in sync.
- **Device-key authentication** — on the LAN the app connects like a browser; for
  remote access it pairs once and then signs challenges automatically — no username,
  no password (see [Access model](#access-model-lan-vs-remote)).

**Install:** grab the debug APK from
`android/app/build/outputs/apk/debug/app-debug.apk` (build it yourself below — the
release APK is built the same way with signing), allow "install from this source", then
point it at your server in **Settings → Server URL** (e.g. `http://10.86.12.88:8484`)
and tap **Test Connection**.

**Build it yourself** (JDK 17 + Android SDK API 34, or just open `android/` in Android
Studio and press Run):

```bash
cd android
./gradlew :app:assembleDebug          # Windows: gradlew.bat :app:assembleDebug
./gradlew :app:testDebugUnitTest      # JVM unit tests
```

Full app documentation: [android/README.md](android/README.md).

## Access model — LAN vs remote

| | On your LAN / intranet | Remote (away from home) |
|---|---|---|
| **Browser** | Just open `http://<server-ip>:8484` — **no key, no login, no password** | Device key required (pair a device first) |
| **Android app** | Connects exactly like a browser — enter the server URL, done | Pair once on the LAN, then sign-in is automatic forever |
| **What authenticates you** | Your position on the trusted private network | A per-device **private key** (SSH-style: server issues a challenge, the device signs it) |

How the device key works:

1. **Pair on the LAN, once.** In the Android app (Settings → Device key pairing →
   **Pair with server**) while on the same Wi-Fi as the server. The server generates a
   private key and transfers it to the device over the trusted LAN. That is the only
   moment trust is established — there is no username or password anywhere in the flow.
2. **Go remote.** Away from home (cellular, another network), the server rejects
   unauthenticated requests. The paired device transparently requests a challenge,
   signs it with its private key and gets a session — you never notice, and you never
   type credentials.
3. **Revoke anytime.** Remove the device on the server or tap **Remove key** in the
   app; the key stops working immediately.

LAN clients stay keyless by design (`OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST=1`, the
compose default): anyone on your private home network can browse and learn without
setup, exactly like a household media server. Set the flag to `0` if you want the key
enforced on the LAN too — the trade-off is that the web browser cannot sign challenges
yet, so LAN browsers would need pairing support first.


## Privacy & legality

- 🔒 **Cookies are used only to talk to Coursera.** They are never displayed, logged or
  uploaded. All content is stored on your disk.
- 🏠 **Your network, your rules.** Run the server loopback-only on a laptop, or deploy it
  on your own NAS/server with Docker for whole-home access. LAN clients need no key;
  remote clients authenticate with a per-device private key — never a username/password
  pair. Never port-forward the raw port to the WAN unprotected.
- 🍪 **No Coursera credentials on your phone.** The Android app talks only to your own
  server and never touches Coursera cookies or admin endpoints.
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
<summary><b>How do I watch on my phone?</b></summary>
Install the <a href="#android-companion-app-apk">Android app</a> (APK), point it at your
server's URL while on the home Wi-Fi, select the lessons you want and tap <b>Sync Selected
to Phone</b>. On the LAN no key is needed; when you later leave home, pair the device once
on the LAN and it keeps working remotely via its device key — no username or password.
Downloaded lessons play in airplane mode and your progress syncs back when you reconnect.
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
- **Android JVM unit tests** — lane policy, download selection, progress reconciliation,
  URL security policy; APK built and exercised against the live server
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

- [x] Device-key authentication for remote access (LAN stays keyless by default)
- [x] Android companion app (APK): offline sync, playback, progress round-trip
- [x] LAN full-speed parallel downloads in the Android app
- [ ] Web-browser support for device-key challenges (today only the app can sign)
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
