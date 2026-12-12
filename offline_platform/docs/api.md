# HTTP API

Base URL: `http://127.0.0.1:8000`. Interactive documentation is served at `/docs`;
the OpenAPI document is at `/openapi.json`.

All responses are JSON unless noted. Absolute filesystem paths are not exposed; media is
addressed by numeric resource identifiers.

## Health

| Method | Path | Response |
|---|---|---|
| GET | `/api/health` | `status`, `version`, `database`, `library_root`, `library_root_exists`, `courses`, `lessons` |

## Library — `/api/library`

| Method | Path | Notes |
|---|---|---|
| GET | `/courses` | Query: `q`, `collection`, `limit` (1–500, default 200), `offset`. Returns `{courses, total}` |
| GET | `/courses/{course_id}` | Course summary plus ordered `modules[].lessons[]` |
| GET | `/courses/{course_id}/modules` | Module list only |
| GET | `/courses/{course_id}/manifest` | Versioned import manifest for the course |
| GET | `/lessons/{lesson_id}` | Lesson with resources and progress |
| GET | `/lessons/{lesson_id}/resources` | Resource list only |
| GET | `/search?q=` | Matching courses and lessons (`q` 1–200 chars) |
| POST | `/import` | Body `{path?, media_root?}`; path must be inside the library root |
| POST | `/rescan` | Re-imports the configured library root |

`POST /import` and `POST /rescan` return
`{courses, modules, lessons, resources, skipped[], errors[]}`.

Errors: `400` invalid or missing path, `403` path outside the library root, `404` unknown
course/lesson/manifest.

## Media

| Method | Path | Notes |
|---|---|---|
| GET | `/api/artwork/{course_id}` | Poster image; `403` when outside library/media roots |
| GET | `/api/library/resources/{resource_id}/file` | Streams video/audio/attachment. Supports `Range`; partial responses are `206` with `Content-Range` |
| GET | `/api/library/lessons/{lesson_id}/subtitles` | WebVTT converted from the lesson's SRT |
| GET | `/api/library/lessons/{lesson_id}/reading` | Sanitized HTML with a restrictive CSP |
| GET | `/api/library/lessons/{lesson_id}/transcript` | Extracted text for search and the reading sidebar |
| GET | `/api/library/courses/{course_id}/asset/{asset_path}` | Images/CSS referenced by a reading; traversal is rejected |

Readings are sanitized server-side (scripts, remote URLs and frames removed) and are framed
by the client with `sandbox=""`.

## Progress — `/api/progress`

| Method | Path | Body / response |
|---|---|---|
| GET | `/lessons/{lesson_id}` | `{completed, position_seconds, updated_at}` |
| PUT | `/lessons/{lesson_id}` | `{completed?, position_seconds?}` (`position_seconds >= 0`) |
| GET | `/courses/{course_id}` | `{course_id, completed_count, lesson_count, progress_percent, last_lesson_id, last_accessed}` |

`PUT` also updates the course's `last_lesson_id`, which powers "Continue learning".

## Settings — `/api/settings`

| Method | Path | Notes |
|---|---|---|
| GET | `` | Returns `library_root`, `media_root`, `cookies_path`, `cookies_exists`, `download_dir`, `downloader_python`, `subtitle_languages`, `download_quizzes`, `download_reading_audio`, `playback_speed` |
| PUT | `` | Any subset of the writable fields; `cookies_exists` is derived |

Cookie file contents are never returned — only the path and whether the file exists.

## Downloads — `/api/downloads`

| Method | Path | Notes |
|---|---|---|
| POST | `` | Body `{url, destination?, options?: {quizzes?, reading_audio?, subtitles?}}`; `201` with the job |
| GET | `` | Up to 50 most recent jobs |
| GET | `/events` | Server-sent events carrying job updates |
| GET | `/{job_id}` | Job plus `recent_log[]` |
| POST | `/{job_id}/cancel` | Terminates a running job; `409` when it is not running |
| POST | `/{job_id}/retry` | Creates a new job from the stored options; `201` |

The destination must resolve inside the configured library root (`400` otherwise). The job
status progresses through `queued` → `running` → `importing` → `completed`, or ends as
`failed` / `cancelled`.

## Frontend

Any other GET path returns the SPA `index.html` so client-side routes survive a reload. A path
beginning with `api/` that no route claimed returns a JSON `404` instead of HTML.
