# User guide

Everything below works with the network disconnected; the browser only talks to
`127.0.0.1`.

## Library

The home page (**My courses**) lists every course found in the library root.

- Courses that belong to a downloaded Professional Certificate are grouped under the
  certificate title, with the certificate group first. The three standalone courses appear
  after the groups.
- Each card shows the title, module and lesson counts, a progress bar and the percentage
  completed.
- **Continue learning** jumps straight to the lesson you last opened; **Start learning**
  opens the course overview.
- The search box (**Search courses and lessons**) filters by course title, description and
  lesson title. Lesson matches are listed separately under **Matching lessons** and link
  directly to the lesson.

If the library is empty, the page says so and offers a rescan; the backend also imports
automatically on first start.

## Course overview

Clicking a card opens the course page: description, **Modules**, **Lessons**, **Completed**
counters, course progress and the full **Course content** outline. Lessons already finished
carry a **Done** marker. Selecting a lesson opens it in the learning view.

## Learning view

The lesson page has a content sidebar (collapsible on narrow screens) and the main pane.

| Lesson type | Behaviour |
|---|---|
| Video | HTML5 player, subtitle tracks from the archive, playback speed selector, position saved periodically and on pause/exit, completion recorded at the end |
| Audio | Audio player plus a synchronized transcript when subtitles exist |
| Reading | Sanitized page in a sandboxed frame; images and local assets resolve from the archive |
| Quiz | Self-review panel — see below |
| Attachment | Download links for the files stored with the lesson |
| Not downloaded | A clear unavailable state instead of a broken player |

Controls:

- **Speed** cycles the playback rate; the default comes from Settings.
- `Resumed from N s.` appears when a previous position was restored.
- **Mark as complete** / **Mark as incomplete** toggles completion manually.
- Previous/next lesson navigation stays inside the course.
- If a video has no subtitle track, the page says so instead of failing silently.

### Quizzes

Coursera does not expose quiz answer keys to downloads, so the platform does not invent them.
A downloaded quiz runs in **self-review** mode: read the questions and the lecture material,
then mark the lesson complete. Quiz files downloaded with `--quiz` are listed as attachments.
Graded assignments are out of scope.

## Progress and resume

Progress is stored per lesson in the local database, together with the last position and the
last lesson opened in each course. Re-importing the library keeps progress because lessons are
matched by a stable key.

## Downloads

The **Downloads** page wraps the existing CLI:

1. Paste a Coursera course, specialization or certificate URL.
2. Optionally change the destination (it must stay inside the library root), subtitle
   languages, and enable quizzes or reading narration.
3. Submit. The job moves through queued → running → importing → completed while its log
   streams into the page.
4. When the CLI exits successfully, the library is re-imported automatically, so the new
   course appears without restarting the server.

**Cancel** terminates the actual downloader process; **Retry** creates a new job with the same
options. Failed jobs keep their error and log for inspection.

## Settings

The **Settings** page edits local paths and defaults — library root, media root, cookies path,
download directory, downloader interpreter, subtitle languages, quiz/narration flags and
default playback speed. It shows whether the cookies file exists but never displays its
contents. **Saved.** confirms a write.

## Offline behaviour

- All course content comes from the archive through the local API.
- The only optional network activity is a download you start yourself.
- The automated offline test blocks every non-local request and asserts that none were made
  during browsing, searching, video range requests, reading and progress updates.
