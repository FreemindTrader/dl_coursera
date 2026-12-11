# IBM RAG and Agentic AI: full certificate download and Jellyfin verification

Repository: `FreemindTrader/dl_coursera` · Branch: `feature/jellyfin-nfo-and-ibm-certificate`
· Date: 2026-12-11 · Cookies: `C:\Coursera\CourseraCookies.txt` (not reproduced here)

## Result

The Coursera Professional Certificate `ibm-rag-and-agentic-ai` was downloaded in full,
audited per outline item, exported as one Jellyfin show with 10 seasons (one per course),
and verified with FFprobe and the exporter's NFO validator.

| Item | Result |
|---|---|
| Certificate | IBM RAG and Agentic AI (`child~cNtZPPIUSE6qMCsNKQuY0w`) |
| Courses | 10, in the certificate's `courseIds` order |
| Download | exit 0 in `1 h 9 m 34 s`; 358 tasks, no failed download |
| Archive | `C:\Coursera\Archive\ibm-rag-and-agentic-ai`, 3.84 GiB |
| Media | 110 MP4, 110 SRT, 110 HTML, 86 MP3, 52 PNG |
| Completeness | 418 items: 220 COMPLETE, 0 PARTIAL, 0 MISSING, 42 UNSUPPORTED, 156 ACCESS-RESTRICTED |
| Jellyfin export | exit 0 in `2 m 18 s`; 110 episodes, 10 seasons, 121 NFO, 110 thumbnails |
| Verification | 110/110 media verified, 0 errors, 1 informational warning |
| Output | `C:\Coursera\Jellyfin\IBM RAG and Agentic AI` (3.5 GiB) |

## Cookies and course order

Every authenticated request returned HTTP 200. The certificate payload was fetched once and
cached at `C:\Coursera\Archive\ibm-rag-and-agentic-ai\.cache\certificate.json` without
cookies or signed media URLs. The 10 courses, in order:

| # | Course |
|---|---|
| 1 | Develop Generative AI Applications: Get Started |
| 2 | Build RAG Applications: Get Started |
| 3 | Vector Databases for RAG: An Introduction |
| 4 | Advanced RAG with Vector Databases and Retrievers |
| 5 | Build Multimodal Generative AI Applications |
| 6 | Fundamentals of Building AI Agents |
| 7 | Agentic AI with LangChain and LangGraph |
| 8 | Agentic AI with LangGraph, CrewAI, AutoGen and BeeAI |
| 9 | Build AI Agents using MCP |
| 10 | RAG and Agentic AI Capstone Project |

## Download

```bash
python dl_coursera_run.py "ibm-rag-and-agentic-ai" \
    --spec \
    --cookies "C:/Coursera/CourseraCookies.txt" \
    --outdir "C:/Coursera/Archive" \
    --download-reading-audio \
    --verify-download
```

Layout: `C:\Coursera\Archive\ibm-rag-and-agentic-ai\NN@<course-slug>\NN@<module>\NN@<lesson>\NN@<item>\`.
The `.cache` at the certificate root holds the spec crawl and the certificate metadata; the
child courses intentionally have no separate `.cache`.

## Completeness audit

Initial `--verify-download` reported `items=0` for every course. Root cause: the auditor
read `.cache/crawl.json` from each child course, but a `--spec` download stores the whole
outline in the certificate-root cache. The auditor was fixed to map the spec cache to the
numbered child directories (and to ignore `resource/`), then re-run offline:

```bash
python dl_coursera_run.py "ibm-rag-and-agentic-ai" \
    --verify-only --spec --outdir "C:/Coursera/Archive"
```

| Course | Items | Complete | Partial | Missing | Unsupported | Restricted |
|---|---:|---:|---:|---:|---:|---:|
| 01 Develop Generative AI Applications | 44 | 33 | 0 | 0 | 8 | 3 |
| 02 Build RAG Applications | 33 | 16 | 0 | 0 | 5 | 12 |
| 03 Vector Databases for RAG | 35 | 19 | 0 | 0 | 1 | 15 |
| 04 Advanced RAG | 26 | 14 | 0 | 0 | 0 | 12 |
| 05 Build Multimodal GenAI Applications | 36 | 24 | 0 | 0 | 0 | 12 |
| 06 Fundamentals of Building AI Agents | 53 | 33 | 0 | 0 | 2 | 18 |
| 07 Agentic AI with LangChain/LangGraph | 49 | 32 | 0 | 0 | 0 | 17 |
| 08 Agentic AI with LangGraph/CrewAI/AutoGen/BeeAI | 44 | 24 | 0 | 0 | 0 | 20 |
| 09 Build AI Agents using MCP | 44 | 19 | 0 | 0 | 8 | 17 |
| 10 RAG and Agentic AI Capstone | 54 | 6 | 0 | 0 | 18 | 30 |
| **Total** | **418** | **220** | **0** | **0** | **42** | **156** |

`UNSUPPORTED` items are enumerated with title, type and reason; `ACCESS-RESTRICTED` items are
locked for this account or external LTI labs. Both categories are content Coursera does not
serve to this downloader/account, not silently lost files. Within that boundary there are
no partial or missing items: every accessible lecture, subtitle, reading page and its assets
is present.

## Export

```bash
python dl_coursera_run.py --media-export-only \
    --media-source "C:/Coursera/Archive/ibm-rag-and-agentic-ai" \
    --jellyfin-organization certificate \
    --media-profile jellyfin \
    --media-output "C:/Coursera/Jellyfin"
```

* Certificate = show, courses = seasons, lectures = episodes.
* 110 MP4 stream-copied with embedded SRT into MKV; no re-encoding.
* 121 NFO files: `tvshow.nfo` + 10 `season.nfo` + 110 episode NFO.
* Show poster 600x600 (certificate logo), fanart 1200x1200 (first course promo photo),
  10/10 season posters (1200x1200 or 1024x1024 WebP).
* 110 thumbnails at 1280x720.
* A first metadata pass missed three season posters because their `promoPhoto` was WebP;
  WebP header parsing was added, and a metadata-only pass added them. NFO and media were
  `unchanged` on that pass.

## Verification

`validation_ibm_jellyfin/verify.json` records the complete machine-checked result.

* `jellyfin.validate_library()` → `ok=True`; 110 media, 110 episode NFO, 0 orphan, 0 missing.
* Season numbers 1..10 match the certificate order and every `season.nfo` `uniqueid` matches
  the corresponding Coursera course ID.
* Every season title equals its Coursera course title; every episode has a non-empty title,
  item unique ID and Coursera lesson URL under that course.
* Episode numbering is contiguous from 1 in every season.
* FFprobe on all 110 output MKVs: H.264 video, AAC audio, SubRip subtitle track.
* Episode counts per season equal the archive video counts exactly
  (16, 8, 8, 6, 9, 16, 15, 14, 15, 3).
* Duration comparison used the exporter tolerance (`max(1 s, 0.5%)`). One file,
  `S06E07 - Build Intelligent Agents for Dynamic LLM Tool Use`, differs by 0.761 s because
  its last subtitle cue (493.928 s) extends past the video/audio end (493.166 s). Packet-level
  check: source and output both have 14,795 video packets ending at 493.166 s and 21,239
  audio packets ending at 493.132 s. No content is missing.
* No `.part` files remain anywhere in the library.
* The archive's 110 reading HTML pages are not episodes; they remain complete in
  `C:\Coursera\Archive` (the media library exports playable items only).

VLC is not installed on this workstation; verification used FFmpeg/FFprobe 9.0.2 and XML
parsing. Jellyfin server scanning/playback was not tested.

## Notes

* Quizzes were not downloaded (`--quiz` was not used). Accessible quizzes appear as
  `UNSUPPORTED` with the reason "use --quiz"; locked quizzes are `ACCESS-RESTRICTED`.
* The `inventory=cache` audit is offline and derives from the spec crawl, including items
  the crawler skipped.
* `media-library.json` records the profile, source fingerprint, source/output durations and
  the per-episode validation result. Signed URLs and cookies are not stored.
