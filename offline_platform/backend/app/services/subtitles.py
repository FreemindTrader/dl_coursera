"""Subtitle conversion for browser playback.

Browsers consume WebVTT. SRT files are converted on the fly without touching the archive.
"""
from __future__ import annotations

import re

_TIMESTAMP = re.compile(
    r'(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})'
)


def _cue_timestamp(match: re.Match[str]) -> str:
    start = '%s:%s:%s.%s' % (match.group(1).zfill(2), match.group(2), match.group(3), match.group(4))
    end = '%s:%s:%s.%s' % (match.group(5).zfill(2), match.group(6), match.group(7), match.group(8))
    return '%s --> %s' % (start, end)


def srt_to_vtt(text: str) -> str:
    body = text.replace('\ufeff', '').replace('\r\n', '\n').replace('\r', '\n')
    converted = _TIMESTAMP.sub(_cue_timestamp, body).strip('\n')
    return 'WEBVTT\n\n%s\n' % converted


def ensure_vtt(text: str) -> str:
    body = text.replace('\ufeff', '').replace('\r\n', '\n')
    if body.lstrip().startswith('WEBVTT'):
        return body.lstrip('\n')
    return srt_to_vtt(body)
