# Screenshots

Captured from the running application (Microsoft Edge, Playwright) against the real archive,
not mockups. Regenerate with:

```powershell
cd offline_platform\frontend
$env:CAPTURE_SCREENSHOTS = "1"
npx playwright test e2e/screenshots.spec.ts
```

| File | View |
|---|---|
| [library.png](../../docs/screenshots/library.png) | Library at 1440×900 |
| [course-overview.png](../../docs/screenshots/course-overview.png) | Course overview |
| [lesson-video.png](../../docs/screenshots/lesson-video.png) | Video lesson |
| [lesson-video-tablet.png](../../docs/screenshots/lesson-video-tablet.png) | Video lesson at 1024×768 |
| [lesson-reading.png](../../docs/screenshots/lesson-reading.png) | Reading lesson |
| [downloads.png](../../docs/screenshots/downloads.png) | Download manager |
| [settings.png](../../docs/screenshots/settings.png) | Settings |
| [ibm-ai-workflow-course.png](../../docs/screenshots/ibm-ai-workflow-course.png) | IBM AI Enterprise Workflow course overview |
| [ibm-ai-workflow-outline.png](../../docs/screenshots/ibm-ai-workflow-outline.png) | Course content with Coursera lesson groups |
| [ibm-ai-workflow-video.png](../../docs/screenshots/ibm-ai-workflow-video.png) | Video lesson for the specialization |
| [ibm-ai-workflow-reading.png](../../docs/screenshots/ibm-ai-workflow-reading.png) | Reading with narration audio |
| [ibm-ai-workflow-quiz.png](../../docs/screenshots/ibm-ai-workflow-quiz.png) | Downloaded practice quiz |
| [ibm-ai-workflow-withheld.png](../../docs/screenshots/ibm-ai-workflow-withheld.png) | Withheld item |

## Library

The **My courses** heading, the search field and **Refresh library**. Certificate groups are
listed first — here `IBM GENERATIVE AI ENGINEERING` (16 courses) — followed by
`IBM RAG AND AGENTIC AI` (10) and `INDIVIDUAL COURSES` (3). Cards show module/lesson counts,
a progress bar, the percentage and **Start learning**. Courses without exported artwork use
their initials.

## Course overview

Poster artwork, the collection label, the real Coursera description, **Modules / Lessons /
Completed** counters and the course progress bar. **Resume learning** and **Coursera page**
are the primary actions; **Course content** lists modules with per-lesson type badges
(`Video`, `Reading`, `Audio`, `Practice quiz`) and a **Done** marker for completed items.

## Video lesson

Top bar with the course title, module, course progress and a link back to the overview. The
sidebar shows the module outline with completion ticks. The player offers a subtitle track
(`1 subtitle track`), a **Speed** selector (`0.75×`–`2×`) and keyboard hints. The lesson is
marked **Completed**, and **Mark as incomplete** is available.

## Tablet lesson view

At 1024×768 the sidebar and player reflow without horizontal scrolling. The screenshot shows
a subtitle rendered over the video, the speed selector, and the **Resumed from 5 s.** notice,
which demonstrates position persistence.

## Reading lesson

The reading is rendered inside a sandboxed frame with its narration audio player at the top,
the real page typography, and the footer note: "Rendered safely from the downloaded reading
page. Scripts and remote resources are blocked." plus an **Open full page** link.

## Downloads

**Coursera URL**, **Destination (optional)** (defaults to `C:\Coursera\Archive`), **Subtitle
languages (optional)**, **Include quizzes**, **Download reading narration**, the cookies
notice ("Cookies file found. Its contents are never displayed."), **Start download**, and the
**Queue** section with its empty state.

## Settings

Sections **LIBRARY** (library root, media library root, default download directory),
**DOWNLOADER** (cookies path with "Cookies file is present.", subtitle languages, quiz and
narration defaults) and **PLAYBACK** (default speed, below the fold). The page states
"Local paths and defaults. Nothing is uploaded."

## IBM AI Enterprise Workflow

Captured against `C:\Coursera\Archive\ibm-ai-workflow`, the sixth course
(`AI Workflow: Machine Learning, Visual Recognition and NLP`).

- **Course overview** — real Coursera description, `MODULES 2` and `LESSONS 11` (the Coursera
  lesson-container count, not the 57 items), collection label
  `IBM AI ENTERPRISE WORKFLOW`, and the placeholder monogram because no Jellyfin artwork was
  exported for this specialization.
- **Course content** — modules in online order with Coursera lesson titles
  (`EVALUATION METRICS`, `MODEL PERFORMANCE`, `LINEAR MODELS`, …) and an item count per lesson,
  including the duplicate `Evaluation Metrics` reading/lecture pair and the withheld
  `Check for Understanding` items marked `Not downloaded`.
- **Video lesson** — the course-objectives lecture plays its real 2:54 MP4, with the
  `EVALUATION METRICS` group above the heading and the grouped sidebar.
- **Reading** — `Evaluation Metrics: Through the Eyes of our Working Example` renders the
  downloaded HTML with its 1:56 narration player inside the sandboxed frame.
- **Quiz** — `Readiness Quiz` renders the downloaded questions (checkboxes and radio inputs)
  with the self-review callout. No answer key is shown because Coursera does not provide one.
- **Withheld item** — `Readiness Quiz Review` is shown at its online position with
  "No offline copy is available for this item." and no completion button, because the account
  cannot access it on Coursera either.
