# Jellyfin NFO metadata generation

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/jellyfin-nfo-and-ibm-certificate`
Base commit: `0457d23` · Date: 2026-12-11

## Objective

Give the media-library exporter a first-class Jellyfin target: real Coursera titles,
descriptions, ordering, course relationships and artwork must be turned into
`tvshow.nfo`, `season.nfo` and `<episode>.nfo`, with two organisation modes:

1. **Course mode** (default, used by the `jellyfin` profile): one show per course, one
   season per module, one episode per playable item.
2. **Professional Certificate mode**: one show per certificate, one season per course,
   one episode per playable item.

The generator must work offline from data already on disk, must never invent metadata,
and must degrade cleanly when Coursera withholds a field.

## Data sources

Every value written to an NFO comes from one of these real sources:

| Source | Used for |
|---|---|
| `<course>/.cache/crawl.json` (`Crawler`, `define.py`) | course/module/lesson/item titles, ordering, IDs, course description, partner, module description |
| `<certificate>/.cache/certificate.json` (`certificate.py`) | certificate title, description, tagline, partner, launch date, course order, course descriptions, artwork URLs |
| Course `promoPhoto` (1200x1200 JPEG) | show poster/backdrop in course mode, season posters in certificate mode |
| Certificate `logo` (600x600 PNG) | show poster in certificate mode |
| `onDemandLectureVideos.v1` / `assets.v1` | video thumbnails used when FFmpeg extracts episode frames |

No language model generates or rewrites text. Signed media URLs and cookies are never
stored in `certificate.json`. `Course` and `ModuleMeta`/`ItemMeta` carry only public
metadata returned by the Coursera APIs the downloader already calls.

## Files

| File | Responsibility |
|---|---|
| `dl_coursera/certificate.py` | Fetch certificate/spec metadata, ordered courses, descriptions, logo and `promoPhoto`; atomic offline cache |
| `dl_coursera/media_export/jellyfin.py` | `ShowInfo`/`SeasonInfo`/`EpisodeInfo`, XML builders, atomic writes, `validate_nfo()`, `validate_library()` |
| `dl_coursera/media_export/artwork.py` | PNG/JPEG size sniffing, poster/fanart/backdrop suitability, byte-stable copies, cached downloads, FFmpeg thumbnails |
| `dl_coursera/media_export/organizer.py` | `build_certificate_plan()`, show/season/episode info assembly, artwork placement, metadata-only execution |
| `dl_coursera/media_export/metadata.py` | Parses new `description`, `id`, `partner`, `brandingImage`, `promoPhoto` fields |
| `dl_coursera/media_export/cli.py` | `--generate-jellyfin-nfo`, `--jellyfin-organization`, `--jellyfin-metadata-only`, `--jellyfin-artwork`, `--fetch-certificate` |
| `dl_coursera_run.py` | `--fetch-certificate` early exit; automatic certificate cache fetch for `--spec` certificate exports |

## NFO contract

All text is XML-escaped by `xml.etree.ElementTree`; numeric elements are coerced with
`int()` so a float or numeric string cannot emit `1.0` or `"1"`.

| File | Elements |
|---|---|
| `tvshow.nfo` | `title`, `plot`, `tagline`, `studio`, `genre` (`Education`), `tag` (`Coursera`, partner, `Professional Certificate`), `premiered`, `year`, `uniqueid` (`type="coursera"`), `website` |
| `Season NN/season.nfo` | `title` (module title, or course title in certificate mode), `seasonnumber`, `plot`, `showtitle`, `uniqueid` |
| `Season NN/SxxEnn - Title.nfo` | `title`, `showtitle`, `season`, `episode`, `plot`, `runtime` (whole minutes, omitted when unknown), `uniqueid`, `tag` (`Module: ...`, `Course: ...`), `website` |

Files are written through `<name>.part` and atomically renamed. Identical existing content
is reported as `unchanged`, so repeated metadata-only exports do not rewrite anything.

## Artwork

Coursera exposes two course images:

* `brandingImage` — a 200x50 JPEG, too small for a library poster.
* `promoPhoto` — a 1200x1200 JPEG, used as the show poster and as a backdrop when no
  landscape image exists.

The exporter sniffs image dimensions from PNG/JPEG headers (no Pillow), accepts a poster
only when it is square/portrait and at least 400 px on the short edge, accepts landscape
fanart at 800 px or wider, and accepts a large square image as a backdrop fallback. In
certificate mode the 600x600 certificate logo is the show poster and each course
`promoPhoto` is its season poster. Images are copied byte-for-byte; differing existing
files are reported as conflicts rather than overwritten. `--jellyfin-artwork off` uses
cached files only and performs no network request.

Episode thumbnails are extracted with FFmpeg at ~25% of the runtime (or the first frame
for very short videos) and written beside the episode as `SxxEnn - Title-thumb.jpg`. In
metadata-only mode, when the exported media does not exist, the thumbnail is extracted
from the archive source instead.

## Usage

```bash
# Course mode: metadata and artwork for an already-downloaded course, no Coursera access
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile jellyfin --jellyfin-metadata-only \
    --media-output ../Coursera-Media

# Course mode alongside a full Jellyfin media export
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/my-course \
    --media-profile jellyfin --media-output ../Coursera-Media

# Professional Certificate: cache metadata once, then export offline
python dl_coursera_run.py --cookies cookies.txt --outdir ../Coursera-Archive \
    --fetch-certificate ibm-rag-and-agentic-ai
python dl_coursera_run.py --media-export-only \
    --media-source ../Coursera-Archive/ibm-rag-and-agentic-ai \
    --jellyfin-organization certificate \
    --media-profile jellyfin --jellyfin-metadata-only \
    --media-output ../Coursera-Media
```

`--generate-jellyfin-nfo` is implied by `--media-profile jellyfin` and by
`--jellyfin-metadata-only`. Certificate mode requires both the spec crawl cache
(`.cache/crawl.json`) and `.cache/certificate.json`; the certificate cache can be created
with `--fetch-certificate` or is fetched automatically after a `--spec` download when
`--jellyfin-organization certificate` is selected.

## Verification

Fixture tests (`test/test_jellyfin_nfo.py`, 15 tests) cover XML escaping, integer fields,
missing optional fields, idempotency, orphan/missing NFO detection, image sniffing,
byte-stable artwork copies, both organisation modes, offline behaviour, certificate
metadata parsing and certificate season order when a middle course is missing.
`test/test_media_cli.py` exercises both modes through the real CLI.

Live sample (real Coursera metadata, no media copy):

```text
validation_jellyfin_nfo/
  Develop Generative AI Applications Get Started/
    tvshow.nfo                 plot = real course description, studio = IBM
    poster.jpg                 1200x1200 (course promoPhoto)
    fanart.jpg                 1200x1200
    Season 01..03/season.nfo   real module titles and descriptions
    Season 01..03/SxxEnn - Title.nfo + -thumb.jpg
  media-library.json
  validation-report.json
```

* `python dl_coursera_run.py --media-export-only --media-source ... --media-profile jellyfin --jellyfin-metadata-only` → exit 0; `20 NFO written`, `16 exported` thumbnails.
* `jellyfin.validate_library(show, require_media=False)` → `ok=True`, 16 episodes, 16 episode NFOs, 0 errors.
* Second run → `0 NFO written, 20 unchanged`, `0 exported, 16 kept` thumbnails.
* Poster/fanart decoded from the live `promoPhoto` URL as 1200x1200; thumbnails are 1280x720 JPEGs.

Full suite: `python -m unittest discover -s test -t .` → `Ran 100 tests`, `OK (skipped=2)`.
`python -m compileall -q dl_coursera dl_coursera_run.py` → exit 0; `git diff --check` → exit 0.

## Known limits

* Coursera's course-material API does not return per-item descriptions, so episode `plot`
  is usually absent. Course and module plots are real. No text is invented to fill them.
* Most courses publish only a 200x50 `brandingImage`; the 1200x1200 `promoPhoto` is used
  instead. When it is square and no landscape artwork exists, `fanart.jpg` is square.
* Course mode has no per-module artwork, so season posters are omitted rather than
  duplicating the show poster.
* Old crawl caches lack `description`, `partner`, `promoPhoto` and module descriptions.
  Re-crawl (or re-download with a current version) to enrich them.
* Jellyfin server scanning/playback was not tested here; validation is structural
  (XML parsing, numbering, file pairing, image dimensions).
