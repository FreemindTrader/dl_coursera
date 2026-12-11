[![](https://img.shields.io/pypi/v/dl_coursera)](https://pypi.org/project/dl-coursera/)[![](https://github.com/FLZ101/dl_coursera/actions/workflows/test-single.yml/badge.svg)](https://github.com/FLZ101/dl_coursera/actions/workflows/test-single.yml)[![](https://img.shields.io/github/license/FLZ101/dl_coursera)](https://github.com/FLZ101/dl_coursera/blob/master/LICENSE.txt)[![](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

## Features

- [x] Download lectures (videos, subtitles, slides)
- [x] Download reading materials
- [x] Download reading narration audio (optional)
- [x] Generate external SRT/ASS subtitles for narration (optional)
- [x] Generate lightweight SKYBOX-compatible MP4 containers (optional)
- [x] Download quizzes
- [ ] Download jupyter notebooks
- [x] Verify that every downloaded item is complete offline
- [x] Generate a playlist for each course
- [x] Select subtitle language(s)

## Install

Python **⩾3.10** is required.

Install the `dl_coursera` package in a virtual environment.

```
$ pip install -U dl_coursera
$ dl_coursera --version
```

Alternatively, you can download `dl_coursera` as a single executable from [https://github.com/FLZ101/dl_coursera/releases/](https://github.com/FLZ101/dl_coursera/releases/). **Note**:

* This may not work if your OS is outdated
* On Windows, SmartScreen may prevent execution of the executable

## How-to

1. Get the cookies file

   Sign into [Coursera](https://www.coursera.org/), then use a browser extension to export cookies as a cookies file which will expire in about two weeks.

   For Chrome/Edge/Firefox, you can use the **Cookie-Editor** extension.

   ![](doc/cookies.png)

2. Enroll

   Navigate to homepage of the **specialization**/**course** you'd like to download, you can see its **slug** at the address bar. **Enroll** in.

   ![](doc/enroll.png)

3. Download

   To download a specialization:

   ```
   dl_coursera --cookies path_of_the_cookies_file --outdir output_directory --spec slug
   ```

   To download a course:

   ```
   dl_coursera --cookies path_of_the_cookies_file --outdir output_directory slug
   ```

   For each course, a `playlist.m3u` file is generated in the course directory. It lists the downloaded videos and can be opened with VLC, mpv, or other video players.

   ---

   Extra options:

   * `--quiz`: include quizzes
   * `--subtitles <languages>`: comma-separated subtitle language codes without spaces, e.g. `en,zh-CN`. Typical codes: `en`, `zh-CN`, `es`, `fr`, `de`, `pt-BR`, `ja`, `ko`, `ru`, `it`, `ar`, `hi`. Default: download the only available language; otherwise English if available.
   * `--download-reading-audio`: download narration audio for reading supplements and add an offline audio player to the reading HTML.
   * `--generate-audio-subtitles`: generate external `.srt` and `.ass` files, plus a `.subtitle-report.json` coverage report, by forced alignment. Requires WhisperX and implies `--download-reading-audio`.
   * `--generate-audio-mp4`: package narration audio in a lightweight H.264 MP4 for SKYBOX. Requires FFmpeg and implies `--download-reading-audio`.
   * `--alignment-device <auto|cpu|cuda>`: forced-alignment device. Default: `auto` (CUDA when available, otherwise CPU).
   * `--alignment-language <code>`: forced-alignment language. Default: `en`.
   * `--alignment-model <name>`: optional WhisperX alignment model override. Default: automatic for the language.
   * `--export-media-library`, `--media-export-only`, `--media-profile`, `--media-output`, `--media-dry-run`, `--media-copy-mode`, `--media-embed-subtitles`, `--media-season-mode`, `--media-replace`: organize downloads into a SKYBOX, Plex, or Jellyfin library. See [Media Library Export](#media-library-export).
   * `--generate-jellyfin-nfo`, `--jellyfin-organization <course|certificate>`, `--jellyfin-metadata-only`, `--jellyfin-artwork <auto|off>`, `--fetch-certificate`: write Jellyfin `tvshow.nfo`/`season.nfo`/episode NFO files and artwork; certificate mode makes one show per Professional Certificate with courses as seasons. See [Jellyfin metadata](#jellyfin-metadata-nfo-and-artwork).
   * `--verify-download`: after downloading, audit every outline item and write `completeness-report.json`; exits non-zero when content is missing.
   * `--verify-only`: audit an existing download without crawling or downloading; works offline and does not need `--cookies`.
   * `--completeness-report <path>`: report location; default `<outdir>/<slug>/completeness-report.json`.

   ![](doc/run.png)

## Reading narration and SKYBOX

All new options are off by default, so existing course downloads are unchanged.

```
# Download reading narration only
dl_coursera --cookies cookies.txt --outdir output --download-reading-audio slug

# Download narration and generate external subtitles (WhisperX required)
dl_coursera --cookies cookies.txt --outdir output --generate-audio-subtitles slug

# Download narration and create a SKYBOX playback MP4 (FFmpeg required)
dl_coursera --cookies cookies.txt --outdir output --generate-audio-mp4 slug
```

`--generate-audio-subtitles` and `--generate-audio-mp4` imply `--download-reading-audio`.
Subtitles preserve every word of the reading transcript: alignment confidence never deletes
text, and every cue time comes from a real word timing rather than an invented one. When a
whole sentence cannot be aligned reliably, its words are listed as unresolved in
`<basename>.subtitle-report.json` instead of being given guessed timings. Cues are split at
clause punctuation into at most two lines of about 40 characters, keep a safe bottom margin,
and last at most about 7 seconds. Each run writes `<basename>.subtitle-report.json` beside
the SRT/ASS with sentence coverage, cue count, the longest cue and any unresolved sentences.
Subtitles stay external — they are never burned into the MP4.

For each narrated reading, related files share one sanitized basename and stay beside the
HTML, for example:

```
01@Course Overview.html
01@Course Overview.mp3
01@Course Overview.mp4
01@Course Overview.ass
01@Course Overview.srt
01@Course Overview.subtitle-report.json
```

The MP4 is a 640x360 H.264 stream at 25 fps with the low-bitrate video track and the
narration audio copied into the container, so its duration matches the narration audio
exactly; AAC is used only when the source audio cannot be stream-copied. The MP3, MP4,
ASS and SRT files share the same sanitized basename, so a player can pair them without any
extra configuration.

The HTML uses a relative path to the local audio file and remains readable when narration
is unavailable. FFmpeg must be installed for MP4 generation. WhisperX is needed only for
subtitle generation; install it with `pip install whisperx` (or `pip install "whisperx[fast]"`
for accelerated alignment) in a Python 3.10–3.13 environment. CPU fallback is automatic
when CUDA is unavailable. WhisperX may also need `python -m nltk.downloader punkt_tab`.

SKYBOX playback itself has not been verified on a headset. The MP4 is a conventional
H.264 container with external ASS/SRT subtitles and should be tested in SKYBOX before
relying on it for a course.

## Media Library Export

A downloaded course is the archive; the media library is a separate, playback-oriented
copy. The exporter only reads the archive and never renames, moves, or deletes original
files. It can run against existing downloads without Coursera cookies or network access.

```
# Preview a SKYBOX export of one course, then execute it
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile skybox --media-output ../Coursera-Media --media-dry-run

python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile skybox --media-output ../Coursera-Media

# Export every downloaded course under an archive root
python dl_coursera_run.py --media-export-only --outdir ../Coursera-Archive \
    --media-profile plex --media-output ../Coursera-Media

# Export automatically after a normal download
python dl_coursera_run.py --cookies cookies.txt --outdir ../Coursera-Archive \
    --generate-audio-subtitles --generate-audio-mp4 \
    --export-media-library --media-profile skybox my-course
```

Profiles:

* `skybox` (default): copies the existing MP4/MKV unchanged and writes external ASS/SRT
  files beside it, so nothing is burned in. Audio-only lessons reuse the lightweight MP4
  produced by `--generate-audio-mp4`; the exporter does not run a second conversion
  pipeline.
* `plex`, `jellyfin`: mux media and subtitles into MKV by default. Streams are copied, not
  re-encoded; MKVToolNix (`mkvmerge`) is preferred and FFmpeg is the fallback. When a
  lesson has no subtitles, its original container is kept rather than converting it for
  no reason. `--media-embed-subtitles` forces embedding for other profiles; pass it with
  `plex`/`jellyfin` only to make the intent explicit.

The library layout is:

```
Coursera-Media/
  Develop Generative AI Applications Get Started/
    Season 01/
      S01E01 - Course Overview.mp4
      S01E01 - Course Overview.ass
      S01E01 - Course Overview.srt
      S01E02 - About this Optional Lesson.mp4
    Assets/
      S01E01 - Course Overview/
        01@course-overview.html
        01@course-overview.mp3
      _resources/resource/...
  media-library.json
```

One Coursera course is one show, one module is one season, and each playable item is one
episode (`S01E01 - Title`). Titles and ordering come from `.cache/crawl.json` when it
exists; otherwise the numeric `NN@` prefixes and directory order are used. Use
`--media-season-mode course` for courses where all lessons belong to one season.
Supplementary files (HTML, PDF, ZIP, source code) are copied under `Assets/` and stay
associated with their lesson. HTML is copied with its local audio and shared `resource/`
dependencies, and relative links are rewritten only in the copy so offline playback keeps
working; the original HTML is untouched.

### Jellyfin metadata (NFO and artwork)

The `jellyfin` profile writes Jellyfin metadata automatically. A metadata-only run writes
only NFO files, artwork and episode thumbnails; it never copies or remuxes media and does
not need Coursera access:

```
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile jellyfin --jellyfin-metadata-only \
    --media-output ../Coursera-Media
```

Course mode (default) writes `tvshow.nfo`, `Season NN/season.nfo` and
`Season NN/SxxEnn - Title.nfo` from the cached Coursera crawl. Titles, plot, studio, tags,
module descriptions and IDs are real Coursera metadata; nothing is generated by a model.

A Professional Certificate becomes one show whose seasons are its courses. Fetch the
public certificate metadata once (this cache contains no cookies or signed URLs), then
export offline:

```
python dl_coursera_run.py --cookies cookies.txt --outdir ../Coursera-Archive \
    --fetch-certificate ibm-rag-and-agentic-ai

python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/ibm-rag-and-agentic-ai \
    --jellyfin-organization certificate \
    --media-profile jellyfin --jellyfin-metadata-only \
    --media-output ../Coursera-Media
```

Season numbers follow the certificate's `courseIds` order even when a course was not
downloaded. Artwork uses the course's 1200x1200 `promoPhoto` (the 200x50 `brandingImage`
is too small for a poster) and the 600x600 certificate logo; square artwork is also used
as a backdrop when Coursera provides no landscape image. `--jellyfin-artwork off` uses
only already-cached images. Episode thumbnails are extracted with FFmpeg, or reused from
the archive when the exported media does not exist yet. Repeated metadata-only runs leave
identical files unchanged.

Episode plots are usually empty because Coursera's course-material API does not expose
per-item descriptions; course and module plots are populated. See
`COURSERA_JELLYFIN_NFO_REPORT.md` for the field mapping and verification evidence.

`media-library.json` records the course, module, lesson, season, episode, source path,
exported paths, duration, stream codecs, subtitle languages, profile, status, source
fingerprint, and validation result. Passwords and signed Coursera URLs are never written.

Repeated exports are incremental: an unchanged source is reused, names stay stable, and
a destination that exists but does not match the manifest is reported as a conflict and
left untouched. `--media-replace` is the explicit opt-in that overwrites such files.
`--media-copy-mode hardlink` hardlinks media when the filesystem supports it and falls back
to copying. `--media-dry-run` prints the plan, conflicts, and estimated size without
writing anything.

FFmpeg/FFprobe are required for validation and for the Plex/Jellyfin fallback muxer.
MKVToolNix is optional but preferred for muxing. WhisperX is not needed by the exporter;
generate subtitles beforehand if the lessons do not already have them. Without a muxer,
`plex`/`jellyfin` exports fail with a clear message instead of silently leaving subtitles
external.

The media organizer was inspired by the documented behaviour of
[Joonas12334/coursera-dl-plex-importer](https://github.com/Joonas12334/coursera-dl-plex-importer)
and upstream Issue #28. That repository has no license file, so its code was not reused;
this implementation is independent. Plex, Jellyfin, Emby, and SKYBOX application playback
and library scans have not been tested here.

Known limitations: generated narration subtitles have no language code and are embedded
as `und`; cross-page HTML links are not exported; and assets with a pre-existing name are
kept rather than overwritten unless `--media-replace` is used.

## Download completeness

A reading page is useless offline when its HTML exists but an image, table, narration
audio or shared `resource/` file is missing. Asset filenames are sanitized and made unique
per download folder, so the names printed in the HTML always match the files on disk.
Every download is written to `<file>.part` and renamed only after the transfer succeeds;
a task that still fails after all retries is reported and makes the command exit non-zero
instead of printing `Done :-)`.

```
# Download and audit in one run
dl_coursera --cookies cookies.txt --outdir output --download-reading-audio \
    --verify-download slug

# Audit an existing download without cookies or network access
dl_coursera --verify-only --outdir output slug
```

`--verify-only` needs no cookies. With `--cookies` the audit reads the live outline, which
also lists item types that are never downloaded; without cookies it uses
`.cache/crawl.json`, which records the items the crawler skipped.

The report has one entry per outline item with module, lesson, position, type, title,
`online_available`, `download_status`, `verification_result`, expected and actual files,
missing assets, failure reason, and content counts (text characters, images, tables,
lists, code blocks, local references). Status values:

* `COMPLETE`: the item's output exists and every local reference resolves.
* `PARTIAL`: the item exists but an asset or reference is missing.
* `MISSING`: a supported item was not downloaded at all.
* `UNSUPPORTED`: the item type is not downloadable (for example `ungradedLti` or
  `coach`); the reason says so.
* `ACCESS-RESTRICTED`: the item is locked for this account or only hosted externally.
* `NOT-APPLICABLE`: reserved for items that do not produce local output.

Unsupported, locked and skipped items keep their title, type and reason in the report, so
they can still be found on Coursera; nothing is silently dropped. Quizzes are listed as
`UNSUPPORTED` with `use --quiz` unless `--quiz` was passed.

## Note

* If math symbols do not render or images do not show in downloaded HTML files, the browser may be opening them from a Flatpak sandbox path such as `file:///run/user/1000/doc/...`, which prevents loading the local `resource/` files. Open the files with a non-Flatpak browser, drag the directory containing `resource/` into the browser window, or make the output directory accessible to the Flatpak sandbox.

## Troubleshooting

1. Check your network

2. Make sure you have enrolled in the specialization/course

3. If the cookies file might have expired, try getting a new one

4. Try upgrading to the latest version

5. Remove the directory `<output-directory>/<slug>/.cache` and try again

6. Visit [the issues page](https://github.com/FLZ101/dl_coursera/issues?q=is:issue). You may find a solution if others has encountered similar issues.

   Or you could create a new issue describing what is going wrong and the steps to reproduce it. Don't forget to attach the file `<output-directory>/<slug>/.cache/main.log` if it exists.

## Star History

[![Star History Chart](https://api.star-history.com/chart?repos=flz101/dl_coursera&type=date&legend=top-left)](https://www.star-history.com/?repos=flz101%2Fdl_coursera&type=date&legend=top-left)
