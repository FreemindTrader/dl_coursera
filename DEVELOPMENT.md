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
