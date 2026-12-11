# Architecture: reading narration, media-library export and download completeness

Repository: `FreemindTrader/dl_coursera` local checkout
Branch: `feature/jellyfin-nfo-and-ibm-certificate` · base commit: `0457d23` · date: 2026-12-11

## Download flow

1. **`dl_coursera_run.py`**
   - Reading-audio flags: `--download-reading-audio`, `--generate-audio-subtitles`,
     `--generate-audio-mp4`, plus alignment device/language/model options.
   - Subtitle/MP4 flags imply audio download.
   - `_options_for_cache()` tracks `download_reading_audio` so a stale `crawl.pkl` is not
     reused when narration support is enabled.
   - After ordinary downloads, `_postprocess_reading_audio()` optionally generates
     external subtitles, the coverage report, and the lightweight MP4.
   - Media export flags run after downloads, or bypass crawl/login entirely with
     `--media-export-only`.
   - `--verify-download`, `--verify-only` and `--completeness-report` run
     `dl_coursera/completeness.py`; the audit exits non-zero when supported content is
     missing.

2. **`dl_coursera/Crawler.py` + `dl_coursera/define.py`**
   - The active course session's `branchId` is resolved via
     `/api/onDemandSessions.v1/?q=byCourse`.
   - Reading supplements use GraphQL `fetchReadingAudio`; the presigned URL is stored on
     the supplement and is never written to reports or manifests.
   - CML text is retained for alignment.
   - Absent narration permission is a warning, not a crawl failure.

3. **`dl_coursera/DLTaskGatherer.py` + `markup.py` + `template/supplement.html`**
   - The original narration file is downloaded beside the reading HTML.
   - Downloader layout: `<course>/<NN@module>/<NN@lesson>/<NN@item>/<NN@.ext>`.
   - The HTML receives a relative `<audio>` element; without audio the page is unchanged.
   - A manifest entry links audio, HTML, basename, reading text, and lesson name.

4. **`dl_coursera/reading_audio.py`**
   - Lazy optional post-processing. WhisperX aligns the supplied CML text; no ASR stage
     replaces it.
   - Every transcript word is kept. Per-word confidence never deletes text; a whole
     sentence is unresolved when its mean score is below `_MIN_SENTENCE_SCORE`.
   - Unresolved sentences are listed in `<basename>.subtitle-report.json` and are not
     assigned fabricated timings.
   - Cues split at clause punctuation, stay within `84` characters / `7 s`, and wrap to at
     most two lines. SRT and ASS are external; ASS uses a safe bottom margin.
   - `create_mp4()` renders a 25 fps 640x360 colour source that outlasts the audio and
     uses `-shortest`; MP3/AAC/ALAC audio is stream-copied with an AAC fallback.
     Subtitles are never burned in.

## Media-library export

`dl_coursera/media_export/` reads a finished archive and writes a separate library:

```text
dl_coursera/media_export/
  metadata.py    crawl.json -> course/module/lesson/item titles, order, descriptions, IDs
  naming.py      Windows/SMB-safe names, byte-aware truncation, stable collisions
  subtitles.py   same-stem SRT/ASS/VTT association and language codes
  assets.py      supplementary copies, HTML dependency rewriting, shared resource/
  muxer.py       mkvmerge preferred, FFmpeg fallback, stream copy only
  validator.py   FFprobe duration and stream checks
  manifest.py    fingerprints and media-library.json
  jellyfin.py    NFO builders, atomic writes, validate_nfo()/validate_library()
  artwork.py     image dimension sniffing, poster/fanart rules, cached downloads, thumbnails
  organizer.py   scan, plan, conflicts, hardlinks, execute; certificate/metadata-only plans
  cli.py         --media-* and --jellyfin-* arguments, export-only discovery
```

`dl_coursera/certificate.py` sits beside `Crawler.py`: it fetches the public Professional
Certificate spec (ordered `courseIds`, descriptions, `partner`, `logo`, `promoPhoto`) and
caches only that metadata in `<certificate>/.cache/certificate.json`.

### Jellyfin metadata contract

* `tvshow.nfo`, `Season NN/season.nfo` and `SxxEnn - Title.nfo` are serialised with
  `xml.etree.ElementTree`; escaping is automatic and numeric fields are `int()`-coerced.
* Course mode: course = show, module = season, playable item = episode.
* Certificate mode: certificate = show, course = season. Season numbers come from the
  certificate's `courseIds` order, not from a compacted list of downloaded folders.
* Values come only from `crawl.json` and `certificate.json`; no generated prose. Missing
  fields are omitted rather than guessed.
* `uniqueid type="coursera"` uses the Coursera course/module/item ID.
* Artwork: 1200x1200 `promoPhoto` for course posters/backdrops and certificate season
  posters, 600x600 certificate logo for the certificate poster. 200x50 `brandingImage` is
  rejected by size. Identical files are `unchanged`; differing files are conflicts.
* `--jellyfin-metadata-only` skips media copy/mux and requires no Coursera access.
  Thumbnails fall back to the archive source when the exported media does not exist.
* `validate_library(show_dir, require_media=False)` validates metadata-only libraries
  (episode NFOs without media) and always ignores `season.nfo` in orphan detection.

## Download completeness audit

```text
dl_coursera/completeness.py
  InventoryItem        one outline item: module/lesson context, type, title, slug, locked
  fetch_inventory()    live onDemandCourseMaterials.v2 outline; includes unsupported types
  cached_inventory()   offline outline from crawl.json plus course['skippedItems']
  cached_assets()      advertised asset names per item
  verify_course()      per-item status, missing assets, content counts, totals
  verify_and_report()  inventory + report JSON + summary + exit code
```

Key contracts:

* Status is per outline item, not per folder: `COMPLETE`, `PARTIAL`, `MISSING`,
  `UNSUPPORTED`, `ACCESS-RESTRICTED`, `NOT-APPLICABLE`.
* A local `src`/`href` is resolved after percent-decoding; a missing file makes the item
  `PARTIAL` even when the HTML exists.
* `UNSUPPORTED` and `ACCESS-RESTRICTED` entries keep title, type and reason so the user
  can reach them online. They never count as missing.
* Asset names are normalized (`markup.normalize_asset_names`) before HTML rendering, so
  rendered names equal downloaded names and duplicates become `name (2).ext`.
* Downloads are written to `<file>.part` and renamed on success. Failed tasks are logged
  and make the run exit non-zero.

Key contracts:

* The downloaded archive is authoritative and immutable. The exporter only reads it and
  refuses an output directory inside the source.
* One course = show, one module = season, one playable item = episode
  (`S01nn - Title`); `--media-season-mode course` collapses seasons.
* `skybox` copies the source container and keeps external ASS/SRT. `plex`/`jellyfin`
  embed subtitles in MKV and preserve video/audio streams by copy.
* Names are derived from metadata and a plan-local used set, never from existing
  destination names, so repeated exports are stable.
* `media-library.json` supports incremental reuse and collision detection through source
  fingerprints. A differing destination is a conflict unless `--media-replace` is given.
* Assets are copied per episode under `Assets/SxxExx - Title/`; the shared `resource`
  tree is copied once per show. HTML links are rewritten only in the copy.
* MKVToolNix, FFmpeg/FFprobe, and WhisperX are optional and only touched when the
  corresponding feature runs.

## Output contract

Archive (unchanged):

```text
01@Course Overview.html
01@Course Overview.mp3
01@Course Overview.mp4
01@Course Overview.ass
01@Course Overview.srt
01@Course Overview.subtitle-report.json
```

SKYBOX library:

```text
Show Name/Season 01/S01E01 - Course Overview.mp4
Show Name/Season 01/S01E01 - Course Overview.ass
Show Name/Season 01/S01E01 - Course Overview.srt
Show Name/Assets/S01E01 - Course Overview/...
Show Name/Assets/_resources/resource/...
media-library.json
```

Plex/Jellyfin library replaces the media with `S01E01 - Course Overview.mkv` containing
the video, audio, and subtitle tracks. Existing video, PDF, quiz, reference, playlist,
and narration behaviour is otherwise unchanged.

Jellyfin metadata adds:

```text
Show Name/tvshow.nfo
Show Name/poster.jpg
Show Name/fanart.jpg
Show Name/Season 01/season.nfo
Show Name/Season 01/S01E01 - Course Overview.nfo
Show Name/Season 01/S01E01 - Course Overview-thumb.jpg
```

Certificate mode produces the same files with the certificate as `Show Name` and each
course as one `Season NN`.
