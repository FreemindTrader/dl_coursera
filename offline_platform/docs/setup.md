# Setup

## Prerequisites

| Requirement | Version used | Purpose |
|---|---|---|
| Python | 3.12.14 (`C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe`) | Backend |
| Node.js / npm | 24.18.0 / 12.0.1 | Frontend build, unit tests, Playwright |
| Microsoft Edge | installed | Playwright channel (`msedge`); no browser download |
| `dl_coursera` checkout | this repository | Downloader invoked by the download manager |
| Coursera archive | `C:\Coursera\Archive` | Source of the library |

Python packages for the backend are listed in `backend/requirements.txt`:

```powershell
& "C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe" -m pip install -r backend\requirements.txt
```

## First run

From `offline_platform`:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-OfflineCoursera.ps1
```

The launcher:

1. chooses Python (`OFFLINE_PLATFORM_PYTHON`, then the `00-Ian-AI` conda env, then `python`
   on `PATH`) and checks that `fastapi` and `uvicorn` import;
2. builds the frontend with npm if `frontend\dist\index.html` is missing or `-Rebuild` is
   passed;
3. serves the API and the built SPA on `http://127.0.0.1:8000`, opening the default browser
   once `/api/health` answers;
4. runs uvicorn in the foreground — close the window or press `Ctrl+C` to stop it.

Options:

```powershell
.\Start-OfflineCoursera.ps1 -Port 8010 -NoBrowser
.\Start-OfflineCoursera.ps1 -Rebuild
```

There is also a convenience copy at `C:\Coursera\Start-OfflineCoursera.ps1` that forwards to
this repository checkout.

## Development mode

Two terminals, with hot reload:

```powershell
# terminal 1 — API on 8000
cd offline_platform\backend
& "C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI\python.exe" -m uvicorn app.main:app --reload --port 8000

# terminal 2 — Vite on 5173, proxying /api to 8000
cd offline_platform\frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. FastAPI's interactive documentation is at
`http://127.0.0.1:8000/docs`.

## Configuration

Defaults live in `backend/app/config.py` and can be overridden by environment variables
before the backend starts:

| Variable | Default | Meaning |
|---|---|---|
| `COURSERA_LIBRARY_ROOT` | `C:\Coursera` | Root scanned for courses and assets |
| `COURSERA_MEDIA_ROOT` | `C:\Coursera\Jellyfin` | Exported media / artwork root |
| `COURSERA_COOKIES_PATH` | `C:\Coursera\CourseraCookies.txt` | Cookies file used by the downloader |
| `DL_COURSERA_PYTHON` | current interpreter | Python used to run `dl_coursera_run.py` |
| `OFFLINE_PLATFORM_DATA` | `backend\data` | Manifests, logs and the SQLite database |
| `OFFLINE_PLATFORM_DB` | `data\platform.db` | Database URL override |
| `OFFLINE_PLATFORM_NO_AUTO_IMPORT` | unset | Set to `1` to skip the startup import |
| `OFFLINE_PLATFORM_PYTHON` | unset | Interpreter used by the launcher and Playwright |

Values changed in the **Settings** page are stored in the database and take precedence over
the defaults above, including `download_dir` (default `C:\Coursera\Archive`). The settings
page never renders cookie file contents, only the path and whether the file exists.

## Library layout

The importer understands both the current and the older cache layouts:

- Certificate groups created with `--spec` carry `collection_title` / `collection_slug`, so
  child courses are grouped under one heading in the library.
- A course directory contains per-module lesson items; each lesson is classified as `video`,
  `audio`, `reading`, `quiz`, `attachment` or `unavailable`.
- Subtitles are discovered from the archive; SRT is converted to WebVTT on demand.
- Exported Jellyfin posters are used as course artwork when present, otherwise the library
  falls back to initials.

## Startup import

On startup, if the database has no courses and `OFFLINE_PLATFORM_NO_AUTO_IMPORT` is not `1`,
the backend imports the configured library root. Re-run an import at any time:

```powershell
curl -X POST http://127.0.0.1:8000/api/library/rescan
```

To import a specific directory inside the library root:

```powershell
curl -X POST http://127.0.0.1:8000/api/library/import -H "Content-Type: application/json" -d "{\"path\":\"C:\\Coursera\\Archive\\ibm-rag-and-agentic-ai\"}"
```

Paths outside the library root are rejected with `403`.

## Resetting the platform

The archive is never written to. To reset only the platform state:

1. stop the server;
2. delete `backend\data\platform.db` (progress, settings, download job history);
3. optionally delete `backend\data\manifests` and `backend\data\logs`;
4. start the launcher again — an empty database triggers a fresh import.
