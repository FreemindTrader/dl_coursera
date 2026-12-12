# Current system: dl_coursera and its existing capabilities

Repository: `FreemindTrader/dl_coursera` · Branch `feature/offline-learning-platform` (from
`master` `e3b49d8`) · Inspected 2026-12-12.

This document records what the repository actually does before the offline platform is added.
It is based on the source tree, the CLI, the 102-test suite and a real archive under
`C:\Coursera`.

## 1. Runtime and packaging

- Python `>=3.10`; the working development interpreter is the conda environment
  `C:\Users\tonyfreemind.SERVER2025\.conda\envs\00-Ian-AI` (Python 3.12.14), which already
  provides FastAPI, SQLAlchemy, uvicorn, httpx, BeautifulSoup, requests and lxml.
- `pyproject.toml` installs the `dl_coursera` console script from `dl_coursera_run:main`.
- The downloader itself is usable without installation: `python dl_coursera_run.py`.
- FFmpeg/FFprobe are on `PATH` (9.0.2); MKVToolNix is not installed.

## 2. Repository structure (existing)

| Path | Role |
|---|---|
| `dl_coursera_run.py` | CLI: parsing, download orchestration, media export, audits |
| `dl_coursera/Crawler.py` | Coursera GraphQL/HTML crawling, course/spec discovery, quizzes, narration URLs |
| `dl_coursera/DLTaskGatherer.py` | Builds concrete download tasks from the crawl tree |
| `dl_coursera/Downloader.py` | Streaming downloads to `.part`, resume, retries |
| `dl_coursera/define.py` | Parsed data structures for courses, modules, lessons, items |
| `dl_coursera/markup.py` | Reading HTML rewriting and asset-name sanitization |
| `dl_coursera/completeness.py` | Per-item completeness audit (COMPLETE/PARTIAL/…) |
| `dl_coursera/certificate.py` | Professional Certificate metadata fetch and cache |
| `dl_coursera/reading_audio.py` | Narration download, WhisperX alignment, SRT/ASS/MP4 generation |
| `dl_coursera/media_export/` | Read-only media library export: organizer, artwork, muxer, Jellyfin NFO, manifest, validator |
| `test/` | 102 unittest tests |
| `docs/engineering/` | Architecture, decisions, known issues, testing evidence, task state |

## 3. Existing archive formats (observed)

A specialization/certificate download keeps one tree and one crawl cache:

```
<library>/<slug>/
  .cache/crawl.json              # {type: Spec, id, name, slug, courses:[{modules:[{lessons:[{items:[]}]}]}]}
  .cache/certificate.json        # optional, certificate metadata
  01@<course-slug>/
    01@<module-slug>/
      01@<lesson-slug>/
        01@<item-slug>/
          01@<item-prefix>.mp4    # video
          01@<item-prefix>.srt    # subtitles
          01@<item-prefix>.html   # reading
          01@<item-prefix>.mp3    # narration audio
          image.png               # reading asset (unprefixed)
    resource/                     # shared CSS/JS/fonts referenced by ../../../../resource/...
    playlist.m3u
```

A standalone course download has the same shape with `type: Course` and no child course
level. Older archives store the cache at `<course>/.cache/crawl.json` with the same keys, so
the importer must not depend on a single layout. Some items may be missing on disk
(quizzes without `--quiz`, labs, coach items); the crawl records them.

Observed on 2026-12-12:

- `C:\Coursera\Archive\ibm-rag-and-agentic-ai`: Spec cache, 10 courses, 110 lectures,
  110 supplements; 110 MP4, 110 SRT, 110 HTML, 86 MP3, 52 PNG on disk.
- `C:\Coursera\generative-ai-engineering-and-fine-tuning-transformers`: Course cache, 2 modules.
- `C:\Coursera\ibm-generative-ai-engineering`: Spec cache, 16 courses (sparse downloads).
- `C:\Coursera\mastering-openclaw-from-setup-to-real-projects`: Course cache, 7 modules.
- `C:\Coursera\Jellyfin`: exported Jellyfin library for the IBM certificate
  (`tvshow.nfo`, `Season NN/season.nfo`, episode NFO, posters, 110 MKVs).

## 4. Capabilities reusable by the platform

| Capability | Reuse |
|---|---|
| CLI download engine and flags | Invoked as a subprocess by the download service; no download logic duplicated |
| `.cache/crawl.json` titles, IDs, ordering | Authoritative source of course/module/lesson/item metadata for import (no invented titles) |
| `.cache/certificate.json` | Certificate title/description/partner/course order for library grouping |
| Directory numeric prefixes | On-disk ordering and stable keys; slugs are truncated to 40 characters, so titles must come from the cache |
| Downloader subtitle handling | SRT files are read directly and converted to WebVTT at serve time |
| Jellyfin export artwork | Poster/season images are reused as library artwork when present |
| NFO output | Optional metadata; the platform reads the crawl cache first and NFOs are not required |
| Completeness audit | Remains a CLI feature; the importer reports missing media without blocking import |
| unittest suite | Regression gate; the platform tests are additive and must not replace it |

## 5. Missing capabilities (to be built)

- No HTTP API, database, importer or manifest writer.
- No browser UI, playback, progress tracking, search or resume.
- No library-level view across downloaded courses; only filesystem directories and NFO.
- No structured download progress events; the CLI prints human-readable log lines.
- No quiz answer data in offline caches; quizzes can only be self-review unless answer keys
  are present.

## 6. Required interfaces

1. **Importer**: library root → normalized courses, modules, lessons, resources, stable keys.
2. **Manifest**: versioned JSON (`course-manifest.json`, schema_version 1) generated from the
   crawler cache + filesystem, written outside the archive to keep it read-only.
3. **Media service**: Range-capable file streaming with path containment checks.
4. **Reading service**: sanitized HTML with local asset URLs rewritten, remote scripts removed.
5. **Progress service**: durable per-lesson status and positions, preserved across rescans.
6. **Download service**: validated Coursera URL → job → CLI subprocess → structured status →
   automatic import.
7. **Settings**: library root, media root, cookies path (path only), download defaults.

## 7. Known limitations carried forward

- Coursera exposes no per-item description, so lesson plots are usually empty.
- A `--spec` archive keeps its crawl cache only at the certificate root; child courses have
  none (handled by mapping the cache to numbered child directories).
- Downloaded HTML references shared `resource/` files through long relative paths; the reading
  service must resolve them against the course root.
- Quizzes are absent unless `--quiz` was used, and answer keys are not available offline.
- No Jellyfin/Plex server or VR headset is available for application-level playback tests.
- `C:\Coursera\CourseraCookies.txt` exists and must never be read into API responses, logs or
  the database; only its path is stored.
