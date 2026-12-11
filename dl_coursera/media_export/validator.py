"""FFprobe-based validation for exported media."""

import json
import os
import subprocess

from . import naming


def probe(path, ffprobe='ffprobe', timeout=120):
    """Return a small normalized FFprobe result for one media file."""

    command = [
        ffprobe,
        '-v',
        'error',
        '-show_entries',
        'format=duration:stream=index,codec_type,codec_name:stream_tags=language,title',
        '-of',
        'json',
        naming.fs_path(path),
    ]
    completed = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    payload = json.loads(completed.stdout or '{}')
    duration = (payload.get('format') or {}).get('duration')
    try:
        duration = float(duration)
    except (TypeError, ValueError):
        duration = None

    streams = []
    for raw in payload.get('streams') or []:
        tags = raw.get('tags') or {}
        streams.append(
            {
                'index': raw.get('index'),
                'type': raw.get('codec_type'),
                'codec': raw.get('codec_name'),
                'language': str(tags.get('language') or '').lower(),
                'title': str(tags.get('title') or ''),
            }
        )
    return {'duration': duration, 'streams': streams}


def compare_duration(source, destination, tolerance=1.0):
    if source is None or destination is None:
        return None
    limit = max(float(tolerance), abs(float(source)) * 0.005)
    return abs(float(destination) - float(source)) <= limit


def validate_media(
    media_path,
    *,
    embed_subtitles=False,
    subtitles=(),
    ffprobe='ffprobe',
):
    """Check that an exported file is playable and carries the expected tracks."""

    errors = []
    if not os.path.isfile(naming.fs_path(media_path)):
        return {'ok': False, 'errors': ['media file is missing'], 'duration': None}

    try:
        info = probe(media_path, ffprobe=ffprobe)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return {
            'ok': False,
            'errors': ['FFprobe failed: %s' % exc],
            'duration': None,
        }

    streams = info['streams']
    if not any(stream['type'] == 'audio' for stream in streams):
        errors.append('no audio stream')
    if info['duration'] is None or info['duration'] <= 0:
        errors.append('invalid duration')

    if embed_subtitles:
        subtitle_streams = [
            stream for stream in streams if stream['type'] == 'subtitle'
        ]
        if len(subtitle_streams) < len(subtitles):
            errors.append(
                'expected %d embedded subtitle tracks, found %d'
                % (len(subtitles), len(subtitle_streams))
            )
        available = {stream['language'] for stream in subtitle_streams}
        for subtitle in subtitles:
            language = subtitle.mux_language
            if language == 'und':
                continue
            if available and language not in available:
                errors.append('missing embedded subtitle language %s' % language)

    return {
        'ok': not errors,
        'errors': errors,
        'duration': info['duration'],
        'streams': streams,
    }


def embedded_languages(media_path, ffprobe='ffprobe'):
    try:
        info = probe(media_path, ffprobe=ffprobe)
    except (OSError, subprocess.SubprocessError, ValueError):
        return set()
    return {
        stream['language']
        for stream in info['streams']
        if stream['type'] == 'subtitle'
    }
