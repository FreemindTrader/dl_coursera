# Docker deployment — Coursera Offline Platform on the NAS

Target: Synology DSM at `dgnas.pcguard.com` (LAN IP `10.86.12.88`), SSH port 22,
DSM web on 5000. Runs the whole platform (FastAPI API + built React UI + dl_coursera
downloader) as **one container**.

## Layout inside the container

| Container path        | Purpose                                   | Env var                   |
| --------------------- | ----------------------------------------- | ------------------------- |
| `/data/library`       | Course library root (`Archive/`, `Jellyfin/`) | `COURSERA_LIBRARY_ROOT` |
| `/data/app`           | SQLite DB (`platform.db`), settings, logs | `OFFLINE_PLATFORM_DATA`   |
| `/data/app/CourseraCookies.txt` | Downloader cookies              | `COURSERA_COOKIES_PATH`   |

The downloader is spawned by the backend with `DL_COURSERA_PYTHON=/usr/local/bin/python`
against `/app/dl_coursera_run.py` (installed from the repo `pyproject.toml`).

## NAS-side directories

```
/volume1/docker/00-Docker/coursera-offline/library    ← bind mount → /data/library
/volume1/docker/00-Docker/coursera-offline/appdata    ← bind mount → /data/app
/volume1/docker/00-Docker/coursera-offline/src        ← clone of this repository
```

## Deploy steps (over SSH)

```bash
ssh <nas-admin>@10.86.12.88
sudo mkdir -p /volume1/docker/00-Docker/coursera-offline/{library,appdata,src}
cd /volume1/docker/00-Docker/coursera-offline/src
# from the workstation: copy the repo (or git clone the public repo)
sudo docker compose -f offline_platform/docker/docker-compose.yml up -d --build
sudo docker logs -f coursera-offline-platform
```

Web UI: `http://dgnas.pcguard.com:8484` (LAN only — do not port-forward to the WAN).

## Getting the existing course library onto the NAS

The workstation library root is `C:\Coursera` (settings `library_root`): it contains the
`Archive\` folder **and** sibling course/program folders (`ibm-generative-ai-engineering`,
`generative-ai-engineering-and-fine-tuning-transformers`, `mastering-openclaw-from-setup-to-real-projects`,
`odc-graphs-and-networks`, …). The container's `COURSERA_LIBRARY_ROOT=/data/library` must
therefore mirror **all of `C:\Coursera`'s course folders**, not only `Archive\`. Copy every
library-root course directory into the library share (robocopy from the workstation):

```powershell
robocopy C:\Coursera\Archive "\\dgnas.pcguard.com\docker\00-Docker\coursera-offline\library\Archive" /E /COPY:DAT /R:2 /W:5 /MT:8
robocopy C:\Coursera\ibm-generative-ai-engineering "\\dgnas.pcguard.com\docker\00-Docker\coursera-offline\library\ibm-generative-ai-engineering" /E /COPY:DAT /R:2 /W:5 /MT:8
robocopy C:\Coursera\generative-ai-engineering-and-fine-tuning-transformers "\\dgnas.pcguard.com\docker\00-Docker\coursera-offline\library\generative-ai-engineering-and-fine-tuning-transformers" /E /COPY:DAT /R:2 /W:5 /MT:8
robocopy C:\Coursera\mastering-openclaw-from-setup-to-real-projects "\\dgnas.pcguard.com\docker\00-Docker\coursera-offline\library\mastering-openclaw-from-setup-to-real-projects" /E /COPY:DAT /R:2 /W:5 /MT:8
robocopy C:\Coursera\odc-graphs-and-networks "\\dgnas.pcguard.com\docker\00-Docker\coursera-offline\library\odc-graphs-and-networks" /E /COPY:DAT /R:2 /W:5 /MT:8
```

Do **not** copy `platform.db` or the settings into `appdata` — a fresh container DB imports
the library automatically and the workstation's settings rows would override the container
environment.

Cookies: copy `C:\Coursera\CourseraCookies.txt` into the `appdata` share as
`CourseraCookies.txt` (keep it out of any public share).

Note: `dgnas.pcguard.com` resolves to a public IPv6 address; from the LAN use
`http://10.86.12.88:8484` (or add a LAN DNS record).

## First-run behavior

- The DB and settings are created automatically in `/data/app`.
- Library root defaults to `/data/library` via `COURSERA_LIBRARY_ROOT`; every course or
  specialization folder directly under it (including `Archive/`) is imported on first scan.
- Downloads run inside the container; new courses land in `/data/library/Archive/<slug>`.

## Verification checklist

- `curl http://dgnas.pcguard.com:8484/api/health` → `{"database": true, ...}`
- Container healthcheck green (`docker ps` STATUS `healthy`)
- Library page lists the imported courses
- A test download completes into `/data/library/Archive`
