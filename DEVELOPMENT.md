# Development

The project uses a modern `pyproject.toml` build and installs its runtime dependencies
from there. To work on it locally:

```
$ python -m venv venv
$ source venv/bin/activate
$ python -m pip install -e ".[dev]"
$ pre-commit install
```

## Optional reading-audio tools

Reading-audio download is pure Python and uses the project's normal dependencies.
Subtitle and MP4 generation are opt-in and not installed by default:

```
$ python -m pip install whisperx          # forced alignment; CPU fallback if no CUDA
$ python -m pip install "whisperx[fast]"  # optional Numba-accelerated alignment
$ python -m nltk.downloader punkt_tab     # required by WhisperX sentence splitting
```

Use Python 3.10–3.13 for the alignment environment; current WhisperX releases do not
support Python 3.14. FFmpeg and FFprobe must also be on `PATH` for MP4 packaging and
audio validation.
The WhisperX module is imported lazily, so ordinary video/PDF/reading downloads do not
require it. Run the offline test suite with:

```
$ python -m unittest discover -v
```

## Subtitle and MP4 contract

WhisperX alignment preprocesses the narration text and returns per-word scores. Keep these
invariants when changing the post-processing:

* Alignment confidence never removes transcript words. A whole sentence is marked
  unresolved only when its mean word score is below `_MIN_SENTENCE_SCORE`; its words are
  still reported, never silently dropped.
* Cue boundaries use real word timings. Unaligned text is reported in
  `<basename>.subtitle-report.json` rather than given a fabricated timestamp.
* Cues split at clause punctuation, then hard-split at word boundaries, and stay within
  `_MAX_CUE_CHARS` / `_MAX_CUE_DURATION`; text wraps to at most two lines.
* `create_mp4` renders a 25 fps colour source that outlives the audio and relies on
  `-shortest`, so the MP4 duration equals the narration duration. MP3/AAC/ALAC audio is
  stream-copied; only a failed copy retries with AAC.
* SRT, ASS, MP3 and MP4 always share the same sanitized basename.

The offline suite mocks alignment and FFmpeg, so run a real lesson as well when changing
this path, for example with the helper in `../validation_second_lesson/verify_postprocess.py`
(uses an isolated WhisperX environment and `NLTK_DATA`) and confirm that
`<basename>.subtitle-report.json`, the SRT/ASS files and the MP4 all appear and that the
FFprobe durations of the MP3 and MP4 match.

## Media library export

`dl_coursera/media_export/` is an independent, read-only consumer of a completed
download. It must never write into the archive; `build_plan()` rejects an output directory
inside the source.

| Module | Responsibility |
| --- | --- |
| `metadata.py` | Read `.cache/crawl.json`, map `NN@` directories to module/lesson/item titles and order |
| `naming.py` | Windows/SMB-safe components, byte-aware truncation, stable collision suffixes |
| `subtitles.py` | Associate same-stem SRT/ASS/VTT files and derive language codes |
| `assets.py` | Copy supplementary files, rewrite local links in copied HTML, preserve HTML dependencies |
| `muxer.py` | Mux subtitles into MKV with `mkvmerge`, fall back to FFmpeg |
| `validator.py` | FFprobe duration and stream-track checks |
| `manifest.py` | Fingerprints, `media-library.json`, incremental lookup |
| `jellyfin.py` | Jellyfin NFO builders, atomic writes, `validate_nfo()` and `validate_library()` |
| `artwork.py` | PNG/JPEG size sniffing, poster/fanart/backdrop rules, cached image downloads, FFmpeg thumbnails |
| `organizer.py` | Plan/execute exports, conflicts, hardlinks, assets, seasons and episodes; certificate and metadata-only planning |
| `cli.py` | `--media-*`, `--jellyfin-*` and `--fetch-certificate` arguments, export-only entry point |

`dl_coursera/certificate.py` fetches and caches public Professional Certificate metadata
(ordered courses, descriptions, logo and `promoPhoto`). Certificate organisation requires
both the spec crawl cache and `.cache/certificate.json`; the cache never stores cookies or
signed URLs. Course mode maps a course to a show and modules to seasons; certificate mode
maps a certificate to a show and courses to seasons, keeping the certificate's own order.

Design rules:

* The archive is immutable. Copy or link into the media output; never move or rename
  source files.
* Names are generated from metadata, not existing destination listings, so repeated
  exports are stable. Existing destinations are handled through the manifest, conflicts,
  and `--media-replace`.
* Media is stream-copied. MKV is created only when subtitles are embedded.
* Optional tools are resolved at execution time; a normal download must not import or
  require them.
* `und` is used when a subtitle has no language suffix rather than guessing a language.

Run the exporter tests (included in the normal suite):

```
$ python -m unittest test.test_media_naming test.test_media_muxer test.test_media_export test.test_media_cli test.test_jellyfin_nfo -v
```

Jellyfin/NFO tests are fixture-based and offline. They patch FFprobe/FFmpeg, so they run
without real media; `organizer.artwork.cache_remote_image` is patched to fail in offline
tests, proving that metadata-only runs make no network request. For a live sample that
exercises real descriptions and the 1200x1200 `promoPhoto`, use the commands in
`COURSERA_JELLYFIN_NFO_REPORT.md` against a downloaded archive.

For real media, `../validation_media_export/validate_real_export.py` exercises all three
profiles against a saved course and checks source immutability, durations, streams, HTML
dependencies, and the incremental second run.

## Download completeness

`dl_coursera/completeness.py` is a read-only auditor plus a live-outline reader:

| Function | Responsibility |
| --- | --- |
| `fetch_inventory(cookies_file, slug)` | Read `onDemandCourseMaterials.v2` and list every item, including locked and unsupported types |
| `cached_inventory(course_dir)` | Offline inventory from `.cache/crawl.json`, including `skippedItems` recorded by the crawler |
| `cached_assets(course_dir)` | Advertised asset names per item from the cache |
| `verify_course(course_dir, inventory)` | Classify every item and build the report dictionary |
| `verify_and_report(...)` | Resolve the inventory, write JSON, print the summary, return `(report, exit_code)` |

Contracts:

* A page is `COMPLETE` only when its HTML has meaningful content and every local
  `src`/`href` resolves. Percent-encoded names (`my%20chart.png`), `name (2).ext`
  collision suffixes and case differences are resolved before a reference is called
  missing.
* HTML filenames must equal downloaded filenames. `markup.normalize_asset_names()` runs
  before `CML.to_html()` for every download folder, so `<img src>` cannot drift from the
  file written by `DLTaskGatherer`.
* The auditor writes only the requested report file and never mutates the archive.
* Unsupported, locked and skipped items are reported with title, type and reason. The
  crawler records them in `course['skippedItems']` so an offline audit can still name
  them; a cache produced by an older version has no such records.
* `DownloaderBuiltin` writes `<file>.part` and renames on success, leaving no truncated
  asset when a transfer or process fails. `download()` returns permanently failed tasks;
  the CLI logs them and exits non-zero.
* With `--spec`, each child course is audited separately and writes its own report.

Focused tests:

```
$ python -m unittest test.test_markup_assets test.test_completeness -v
```

For a real check, `../validation_coursera_completeness/` holds the audit report and log of
an authenticated download of the saved validation course.

Build a source distribution and wheel with:

```
$ python -m build
```

## Publishing

Publishing to PyPI is automated by `.github/workflows/publish.yml`. Pushing a tag such
as `v1.2.0` builds the distributions, runs `twine check`, and uploads them with PyPI
trusted publishing. The GitHub `Release` environment must be configured for trusted
publishing before the first release.

### Set up trusted publishing

1. In the GitHub repository, open **Settings -> Environments**, create an environment
   named exactly `Release`, and save it. No environment secrets are needed because
   trusted publishing uses OIDC instead of a PyPI token.

2. On PyPI, sign in to the account that owns the `dl_coursera` project, open
   **Publishing**, and add a new trusted publisher with these values:

   * Owner: `FLZ101`
   * Repository name: `dl_coursera`
   * Workflow name: `publish.yml`
   * Environment name: `Release`

3. Trigger a release by pushing a version tag:

   ```
   git tag v1.2.0
   git push origin v1.2.0
   ```

   You can also run **Actions -> Publish to PyPI -> Run workflow** manually.

To test the release pipeline without touching the real project, add the same trusted
publisher on TestPyPI and temporarily point the publish action at
`https://test.pypi.org/legacy/`.

### Publish locally

Install the build and upload tools in the active virtual environment:

```
$ python -m pip install --upgrade build twine
```

Clean any previous build output and create fresh distributions:

```
$ rm -rf build dist dl_coursera.egg-info
$ python -m build
$ twine check --strict dist/*
```

Upload to TestPyPI first to verify the package metadata and contents:

```
$ python -m twine upload --repository testpypi dist/*
```

When the test upload looks good, publish to PyPI:

```
$ python -m twine upload dist/*
```

For local publishing you need a PyPI API token or account credentials for the
`dl_coursera` project. With an API token, use `__token__` as the username and the
token as the password:

```
$ TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-... python -m twine upload dist/*
```

You can configure `twine` repositories and credentials in `~/.pypirc` instead of
passing them on every command.
