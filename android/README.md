# Coursera Offline — Android app

Native Android client (Kotlin + Jetpack Compose + Material 3) that selectively syncs
courses from your **Coursera Offline Platform** NAS deployment to the phone for fully
offline study, and synchronizes learning progress back.

Status: **P0 complete.** The debug APK builds on this workstation
(`android/app/build/outputs/apk/debug/app-debug.apk`, 21.5 MB) and all 18 JVM unit
tests pass (`gradlew :app:testDebugUnitTest`). Backend: 112 tests OK incl. the
HTTP-Range contract test; Range/206 resume verified against the live NAS. The
real-device/emulator acceptance scenario (airplane-mode playback + re-sync) still
requires a phone or emulator and has NOT been executed. The NAS Docker deployment and
web UI are untouched.

## Features (P0)
- **Home / Courses / Downloads / Settings** tabs, dark Netflix-style theme.
- Offline-first: cached courses, continue-watching and progress render instantly from
  Room with no server call.
- Catalog browsing from the NAS with one-tap refresh.
- **Selective sync**: pick individual lessons or whole modules; "Videos only" toggle
  (uncheck to include subtitles/readings/narration). Explicit "Sync Selected to Phone"
  — the whole NAS library is never downloaded. File-count estimate is shown; byte
  totals are marked unavailable because the server API exposes no sizes.
- Download engine: WorkManager queue with configurable concurrency (default 2),
  Wi-Fi-only by default, **HTTP Range resume with validator checks** (206 +
  `Content-Range` + `If-Range`; any mismatch restarts the file — no corrupt appends),
  atomic `.part` → final rename, size validation, insufficient-space guard, per-file
  cancel/retry/delete. Subtitles are fetched automatically with each video.
- Playback: Media3 ExoPlayer with resume position, local VTT subtitles, 10s seek
  controls in the player UI, landscape support; "Not downloaded" state offline.
  Local file first, NAS streaming second.
- Progress sync: recorded offline, queued in Room, reconciled on reconnect with the
  tested policy in `progress/ProgressReconciler.kt` (completion preserved; newer
  timestamp wins; ties → larger position).
- Readings cached with their image assets rewritten to local files; JavaScript and
  cross-file WebView access disabled.
- Security: cleartext HTTP allowed **only** for the trusted private endpoints in
  `network_security_config.xml`; public hosts must use HTTPS; no Coursera cookies or
  `/api/auth`/admin endpoints ever touched. See `docs/API-CONTRACT.md`.

## Project layout
```
android/
  app/src/main/java/com/freemind/courseraoffline/
    MainActivity.kt            bottom tabs + navigation
    CourseraOfflineApp.kt      manual DI container, WorkManager config
    data/api/                  Retrofit interface + DTOs (verified contract)
    data/db/                   Room entities/DAOs (courses, lessons, resources,
                               pending progress, sync state)
    data/prefs/                DataStore settings (server URL, Wi-Fi-only, …)
    data/repo/                 catalog merge (NAS ↔ Room, preserves local state)
    download/                  SelectionEstimator, FileDownloader (Range resume),
                               DownloadQueue, SyncWorker (foreground)
    progress/                  ProgressReconciler (pure, tested), ProgressSyncer
    ui/                        Compose screens (home/courses/downloads/settings/
                               player/reading)
  app/src/test/                JVM unit tests (selection, reconciliation, URL policy)
  docs/API-CONTRACT.md         verified backend contract
```

## Building

Requirements: **JDK 17** and the **Android SDK** (API 34, build-tools 34). There is no
Android SDK on the development workstation used for the platform work, so the APK build
was not executed there; the project is a standard Android Studio build.

```bash
cd android
# The Gradle wrapper is committed; first run downloads Gradle 8.7 automatically.
./gradlew :app:assembleDebug          # macOS/Linux
gradlew.bat :app:assembleDebug        # Windows
# unit tests
./gradlew :app:testDebugUnitTest
```

Output: `android/app/build/outputs/apk/debug/app-debug.apk`

Android Studio: open the `android/` folder, let it sync, press Run. In Android Studio's
SDK Manager install "Android 14 (API 34)" if prompted.

## Connecting to your NAS
1. Settings → Server URL — default `http://10.86.12.88:8484` (editable).
2. "Test Connection" → shows course/lesson counts from `/api/health`.
3. Phone and NAS must share the LAN. **Never expose port 8484 to the internet.**
   Cleartext HTTP is permitted only for `10.86.12.88` and `dgnas.pcguard.com` (see
   `app/src/main/res/xml/network_security_config.xml` — add your own LAN IP there if
   you use a different address). Public hosts must use HTTPS (e.g. via Tailscale
   serve, a P2 option).
4. Courses → Refresh catalog → open a course → select lessons → "Sync Selected to
   Phone". Wi-Fi-only is on by default; disable it in Settings for cellular.
5. Airplane mode: Home/Courses still work; downloaded lessons play with subtitles;
   progress is queued and synced on reconnect ("Sync Progress Now" or automatic).

## Troubleshooting
- **Cleartext connection error** with a custom LAN IP → add the IP to
  `network_security_config.xml` and rebuild, or use HTTPS.
- **Downloads never start** → check the Wi-Fi-only setting ( cellular needs the
  toggle off) and that the NAS is reachable ("Test Connection").
- **Corrupt playback after interrupted sync** → delete the item in Downloads and
  re-sync; the resume logic restarts files whose identity validator changed, but a
  genuinely truncated `.part` without validators is restarted from zero.
- **Storage** → Settings/Downloads shows usage; deleting on the phone never touches
  the NAS.

## Backend changes
None required. The verified backend already supports HTTP Range/206 (test:
`test_video_resource_supports_http_range_resume`). All existing tests pass
(112 backend, 22 frontend).

## Release signing (do NOT commit credentials)
```bash
keytool -genkey -v -keystore release.keystore -alias coursera-offline \
  -keyalg RSA -keysize 2048 -validity 10000
./gradlew :app:assembleRelease
# -Pandroid.injected.signing.store.file=... via Android Studio, or add
# signingConfigs in app/build.gradle.kts reading from environment variables.
```
