# Implementation status

Status vocabulary: `NOT STARTED`, `INVESTIGATING`, `IMPLEMENTING`, `IMPLEMENTED`,
`BUILD VERIFIED`, `TEST VERIFIED`, `INTEGRATION VERIFIED`, `BLOCKED`.

The whole platform was verified on 2026-12-12 against the real archive at
`C:\Coursera\Archive`; evidence and commands are recorded in [testing.md](testing.md).

| # | Requirement | Status | Evidence / notes |
|---|---|---|---|
| 1 | Import downloaded archives into a local library | INTEGRATION VERIFIED | 35 courses / 122 modules / 1399 lessons / 2063 resources imported with 0 errors; real-archive unit test covers a 10-course certificate and the full withheld outline |
| 2 | Browse courses, modules and lessons | TEST VERIFIED | Library, course overview and lesson navigation exercised by Playwright; Coursera lesson grouping and withheld items covered by E2E and unit assertions |
| 3 | Video playback with subtitles | TEST VERIFIED | E2E checks a local `<video>`, a `206` range response, subtitle tracks and completion persistence; the downloaded specialization plays a 2:54 lecture from its local MP4 |
| 4 | Audio playback | IMPLEMENTED | Audio player with transcript and speed control; unit-tested. The imported archives contain narration audio inside reading lessons, not standalone audio lessons, so the E2E audio test is skipped |
| 5 | Reading renderer | TEST VERIFIED | Sanitized HTML in a `sandbox=""` iframe; E2E asserts real text renders; scripts and remote resources stripped, CSP enforced |
| 6 | Progress and resume | TEST VERIFIED | `PUT /api/progress/lessons/{id}` persists position/completion; E2E verifies persistence across navigation; course "last lesson" drives Continue learning |
| 7 | Practice quizzes | IMPLEMENTED | Downloaded quiz pages render as sanitized questions with a self-review callout; 9 such pages exist in the IBM AI Enterprise Workflow archive. Answer keys are not exposed by Coursera and are deliberately not fabricated |
| 8 | Download manager wrapping the existing CLI | TEST VERIFIED | URL validation and path containment E2E-tested; job runner executes `dl_coursera_run.py`, streams logs via SSE, imports on exit 0. No live download was started in tests |
| 9 | Offline verification | TEST VERIFIED | Dedicated E2E blocks every non-local request and asserts `blocked == []` while browsing, searching, streaming and saving progress |
| 10 | Launcher | TEST VERIFIED | `Start-OfflineCoursera.ps1` started the service on port 8011; the same backend now reports 35 courses and 1399 lessons through `/api/health` |
| 11 | Coursera outline parity, including withheld items | INTEGRATION VERIFIED | The six IBM AI Enterprise Workflow courses match `.cache/crawl.json` module-for-module and item-for-item, with locked quizzes/labs shown as unavailable; the capability review is in [testing.md](testing.md#specialization-outline-parity) |
| 12 | Documentation | TEST VERIFIED | This documentation set, the root README section and committed screenshots |

## Honest limits

- Quizzes are self-review only; no answer key is invented or inferred.
- No Jellyfin/Plex/Emby server or SKYBOX headset test was run for the platform. The platform
  only reads archives and exported artwork, so server playback is not part of its contract.
- The audio player is unit-tested but not exercised end-to-end against a standalone audio
  lesson, because the current archive has none; narration audio lives inside reading lessons,
  which the reading player covers.
- Playwright uses the installed Microsoft Edge (`msedge`); no browser binaries are downloaded.
