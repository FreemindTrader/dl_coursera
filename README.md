[![](https://img.shields.io/pypi/v/dl_coursera)](https://pypi.org/project/dl-coursera/)[![](https://github.com/FLZ101/dl_coursera/actions/workflows/test-single.yml/badge.svg)](https://github.com/FLZ101/dl_coursera/actions/workflows/test-single.yml)[![](https://img.shields.io/github/license/FLZ101/dl_coursera)](https://github.com/FLZ101/dl_coursera/blob/master/LICENSE.txt)[![](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

## Features

- [x] Download lectures (videos, subtitles, slides)
- [x] Download reading materials
- [x] Download reading narration audio (optional)
- [x] Generate external SRT/ASS subtitles for narration (optional)
- [x] Generate lightweight SKYBOX-compatible MP4 containers (optional)
- [x] Download quizzes
- [ ] Download jupyter notebooks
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
