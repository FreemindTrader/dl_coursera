# Verified API Contract (Coursera Offline Platform backend)

Source of truth: `offline_platform/backend/app/` as of tag `v1.1.0` (dl_coursera
`503e882`). Every field below was read from the schemas and verified against the live
NAS at `http://10.86.12.88:8484`. Do not invent fields; extend this document when the
backend changes.

## Conventions
- No authentication on library/progress endpoints; they are meant for a private LAN.
  **Device key authentication (added 2026-12-15):** when the backend runs with
  `OFFLINE_PLATFORM_DEVICE_AUTH=1`, requests from clients outside the trusted private
  network must carry `Authorization: Device <token>` (see Device pairing below).
  The `/api/auth*` routes manage the *Coursera account*, not client authorization.
  Coursera cookies must never be fetched by or stored on the phone.
- Timestamps are ISO-8601 UTC strings (e.g. `2026-12-14T18:13:23Z`).
- Filesystem paths are never returned; only URLs and ids.

## Device pairing (SSH-like key authentication, no username/password)
- `POST /api/device/pair` `{name}` → `{device_id, name, private_key_pem, public_key_pem, created_at}`.
  **Private-LAN clients only (HTTP 403 otherwise).** The server generates an ECDSA P-256
  key pair per device, persists only the public key, and transfers the private key exactly
  once. The client stores it app-privately (`DeviceKeyStore`).
- `POST /api/device/challenge` `{device_id}` → `{nonce (64 hex chars), expires_in_seconds: 120}`.
- `POST /api/device/verify` `{device_id, nonce, signature_b64}` → `{device_id, token, expires_at}`.
  The nonce (UTF-8) is signed with `SHA256withECDSA` (DER, base64); single-use nonce;
  success issues a session token valid for `OFFLINE_PLATFORM_DEVICE_SESSION_TTL_HOURS`
  (default 720 h). Failed signature → 401; stale nonce → 400.
- `GET /api/device/devices` → `[DeviceOut]` and `DELETE /api/device/{id}` → revoke — both LAN-only.
- Enforcement: `OFFLINE_PLATFORM_DEVICE_AUTH=1` requires the token for all guarded API
  routes from non-LAN clients; `OFFLINE_PLATFORM_DEVICE_AUTH_LAN_TRUST=1` (default)
  keeps loopback/private-range clients exempt; `/api/health` and `/api/device/*` are always open.
- Android client: `DeviceAuthClient` + `DeviceAuthInterceptor` attach/renew the token
  transparently (one automatic challenge/verify roundtrip on HTTP 401).

## Catalog
- `GET /api/health` → `HealthOut`
  `{status: "ok"|"degraded", version, database, library_root, library_root_exists, courses, lessons}`
- `GET /api/library/courses?limit=&offset=&q=&collection=` →
  `{courses: [CourseSummaryOut], total}` — CourseSummaryOut:
  `{id, slug, title, description, kind, collection_slug, collection_title, artwork_url,
    source_url, module_count, lesson_count, group_count, completed_count, progress_percent,
    last_lesson_id, last_accessed}`
  - `artwork_url` is `/api/artwork/{course_id}` when local artwork exists, else null.
- `GET /api/library/courses/{course_id}` → CourseDetailOut = CourseSummaryOut +
  `modules: [ModuleOut]`; ModuleOut: `{title, description, position, lessons: [LessonOut]}`.
  **Note: ModuleOut has NO `id` field.**
- LessonOut: `{id, module_id, title, group_title, lesson_type, position, duration,
  available, has_subtitles, progress: ProgressOut, resources: [ResourceOut]}`
- ResourceOut: `{id, kind, name, language, mime, available}` — kinds observed:
  `video`, `audio`, `subtitle`, `reading`. **No size field is exposed** → byte
  estimates for selection are inherently incomplete; Content-Length arrives with the
  actual download.

## Content endpoints (used by the download engine)
- `GET /api/library/resources/{resource_id}/file` → the raw file.
  **Verified live**: HTTP Range requests return `206 Partial Content`,
  `Accept-Ranges: bytes`, `Content-Range: bytes a-b/total`, `Last-Modified` present.
  Resume identity is proven with `If-Range: <Last-Modified>` (no ETag is emitted).
  Automated regression test: `offline_platform/backend/tests/test_api.py::test_video_resource_supports_http_range_resume`.
- `GET /api/library/lessons/{lesson_id}/subtitles?language=en` → `text/vtt` body
  (SRT is converted server-side by `services/subtitles.py`).
- `GET /api/library/lessons/{lesson_id}/reading` → sanitized HTML; asset references are
  rewritten to `/api/library/courses/{course_id}/asset/{relative}` (URL-encoded path);
  scripts/iframes stripped; CSP `script-src 'none'` enforced server-side.
- `GET /api/library/lessons/{lesson_id}/transcript` → plain text.
- `GET /api/library/courses/{course_id}/asset/{asset_path:path}` → raw asset bytes
  (HTML assets are refused by design).
- `GET /api/artwork/{course_id}` → artwork bytes (may be 404 when absent).

## Progress (phone ↔ NAS sync)
- `GET /api/progress/lessons/{lesson_id}` → `ProgressOut`
  `{completed: bool, position_seconds: float, updated_at: ISO string|null}`
- `PUT /api/progress/lessons/{lesson_id}` body `ProgressUpdate`
  `{completed?: bool, position_seconds?: float>=0}` → updated `ProgressOut`.
  **The PUT response echoes `updated_at`** — use it as the server timestamp for
  reconciliation (see `progress/ProgressReconciler.kt` and its tests).
- `GET /api/progress/courses/{course_id}` →
  `{course_id, completed_count, lesson_count, progress_percent, last_lesson_id, last_accessed}`

## Security posture for the Android client
- The phone talks only to the user's private LAN (or Tailscale, P2). Never expose
  port 8484 to the internet.
- Cleartext HTTP is allow-listed in `network_security_config.xml` for the two trusted
  private endpoints only; public hosts must use HTTPS (`isValidServerUrl` enforces
  private-range/`http` vs public/`https` — tested).
- No Coursera cookies, no `/api/auth*`, no settings/import/rescan endpoints are called
  by the app.
