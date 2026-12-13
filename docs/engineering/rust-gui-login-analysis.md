# Rust GUI login mechanism — verified from source

Reference: `external/coursera-dl-gui` (upstream clone) · `src-tauri/src/lib.rs`, `auth.rs`
Date: 2026-12-13. Desktop automation of the running GUI is not available in this environment;
per the task instructions the local Rust source is used as the authoritative reference.
Idea-level reuse only; no upstream source is copied.

## Verified login workflow (lib.rs `open_login_webview`, lines 53-210)

1. Opens an **embedded incognito webview window** (980×720, min 600×500, centered) titled
   "Login to Coursera" pointing at `https://www.coursera.org/?authMode=login`.
2. Polls the webview's **native cookie store** every 600 ms, up to 600 attempts, for a cookie
   named `CAUTH` whose domain is `coursera.org` or ends with `.coursera.org`. Comment in source:
   `CAUTH` is HttpOnly, so `document.cookie` cannot see it; the native cookie API is used.
3. On capture: the window is closed immediately, the cookie header (`name=value; ...` joined for
   all Coursera-domain cookies) is saved to disk, and the session is verified with
   `adminUserPermissions.v1?q=my` (+ `onDemandReferences.v1` fallback), returning a profile.
4. A parallel 5-minute timeout and an explicit cancel event abort the flow.
5. Webview storage is cleared after success so the embedded browser does not stay logged in.

## Cookie storage (auth.rs)

- `save_cookies` writes the raw cookie header string to a single file in the app data dir
  (`get_storage_path`); `read_cookies` returns it; `delete_cookies` removes the file and clears
  webview storage. No encryption upstream; storage outside any repository.
- `check_auth` on startup re-validates the stored cookies (never treats file existence as proof).
- `logout` deletes stored cookies only (local disconnect; no remote revocation).

## Equivalent architecture chosen for our platform

- Backend-controlled **Playwright headful Chromium persistent context** (profile under
  `backend/data/auth/browser-profile/`, git-ignored) navigates to
  `https://www.coursera.org/?authMode=login`. The user signs in normally, including MFA.
- Polling every 1 s (up to 6 min) of `context.cookies()` for `CAUTH` on Coursera domains — same
  detection principle as upstream, without reading arbitrary browser profile databases.
- On capture: browser closes, cookies are written in **Netscape format** to the configured
  `cookies_path` (the existing dl_coursera downloader consumes exactly this file), plus a
  metadata JSON (`data/auth/session.json`: user id, validated-at, expiry, cookie path) that never
  contains cookie values.
- Validation reuses `adminUserPermissions.v1?q=my` via the existing `coursera_api.check_session`.
- Endpoints: `POST /api/auth/login`, `GET /api/auth/status`, `POST /api/auth/cancel`,
  `POST /api/auth/logout`, `GET /api/auth/validate`. Cancel and timeout mirror upstream.
- Logout deletes the cookie file, metadata and browser profile (local disconnect; Coursera
  remote revocation is not attempted, matching upstream).
- Difference from upstream: we keep the browser profile between logins (faster re-login), and
  delete it on logout/account switch; upstream uses incognito + clears storage after success.

## Addendum (live finding, 2026-12-13)

During live verification a Coursera behavior was confirmed that the upstream GUI avoids by
accident: **Coursera rotates the CAUTH cookie inside an active browser profile.** A cookie copy
captured at login validated successfully for ~2 minutes, then started returning HTTP 403 —
while the persistent Edge profile still held a valid session (verified in-profile: HTTP 200,
user id returned; profile CAUTH hash differed from the saved copy).

Consequences and mitigation implemented in `auth_manager.py`:

- The persistent login profile is treated as the canonical session source.
- `sync_session_from_profile` opens the profile headlessly (guarded by a dedicated lock and
  skipped while an interactive login owns the profile) and refreshes the downloader cookie file
  whenever its CAUTH differs from the profile's.
- `stored_session_status(validate=True)` syncs before validating; `validate_for_download` (used
  before every download job) inherits this, so downloads always run with the live session.
- Validation results are cached keyed by cookie-file signature (path + mtime), and any cookie
  write (login or manual import) clears the cached verdict — fixing the stale
  "session invalid" report after a successful re-login.
