"""Optional post-processing for narrated readings.

This module is imported only when subtitle or MP4 generation is requested, so
ordinary course downloads do not require WhisperX, PyTorch, or FFmpeg.
"""

import json
import logging
import os
import re
import shutil
import subprocess
import textwrap

_COPYABLE_MP4_AUDIO_CODECS = frozenset({'aac', 'alac'})
_SENTENCE_END = re.compile(r'[.!?…]+["\')\]]*$')
_PUNCTUATION_SPACE = re.compile(r'\s+([,.;:!?…%"\')\]])')
_MIN_WORD_SCORE = 0.5
_MIN_SEGMENT_SCORE = 0.6


def _run(cmd):
    return subprocess.run(
        cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )


def probe_audio(path, *, ffprobe='ffprobe'):
    """Return ``{'duration': float, 'codec': str}`` for an audio file."""

    if not os.path.isfile(path):
        raise FileNotFoundError(path)

    proc = _run(
        [
            ffprobe,
            '-v',
            'error',
            '-show_entries',
            'format=duration:stream=codec_name,codec_type',
            '-of',
            'json',
            path,
        ]
    )
    data = json.loads(proc.stdout)
    streams = [
        s for s in data.get('streams', []) if s.get('codec_type') == 'audio'
    ]
    if not streams:
        raise RuntimeError('no audio stream in %s' % path)

    try:
        duration = float(data['format']['duration'])
    except (KeyError, TypeError, ValueError):
        raise RuntimeError('missing audio duration in %s' % path)

    return {'duration': duration, 'codec': streams[0].get('codec_name', '')}


def resolve_device(requested='auto'):
    """Resolve ``auto`` to CUDA when available, otherwise CPU."""

    if requested != 'auto':
        return requested

    try:
        import torch
    except ImportError:
        return 'cpu'

    return 'cuda' if torch.cuda.is_available() else 'cpu'


def _clean_word(word):
    # WhisperX uses ``word``; local/test fixtures may use ``text``.
    value = word.get('word') if word.get('word') is not None else word.get('text')
    return str(value or '').strip()


def _mean_word_score(words):
    scores = []
    for word in words:
        try:
            scores.append(float(word['score']))
        except (KeyError, TypeError, ValueError):
            continue
    return sum(scores) / len(scores) if scores else None


def _join_words(words):
    text = ' '.join(words)
    text = _PUNCTUATION_SPACE.sub(r'\1', text)
    return text.strip()


def _sentences_from_words(words):
    """Group timed words into sentence-level segments.

    Only words with explicit start/end times are used. Untimed words are
    dropped rather than assigned invented timestamps.
    """

    segments = []
    current = []
    max_chars = 220

    def flush():
        if not current:
            return
        timed = [w for w in current if w['start'] is not None and w['end'] is not None]
        if timed:
            text = _join_words([_clean_word(w) for w in timed])
            if text:
                segments.append(
                    {
                        'start': float(timed[0]['start']),
                        'end': float(timed[-1]['end']),
                        'text': text,
                    }
                )
        current.clear()

    for word in words:
        text = _clean_word(word)
        if not text:
            continue

        try:
            score = float(word.get('score', 1.0))
        except (TypeError, ValueError):
            score = 1.0
        if score < _MIN_WORD_SCORE:
            # Low-confidence alignments are usually non-spoken material.
            flush()
            continue

        try:
            start = float(word['start'])
            end = float(word['end'])
        except (KeyError, TypeError, ValueError):
            # Flush already timed words, then omit the unmatched word instead
            # of borrowing timestamps from neighbouring passages.
            flush()
            continue

        if end <= start:
            continue

        current.append({'text': text, 'start': start, 'end': end})
        joined = _join_words([_clean_word(w) for w in current])
        if _SENTENCE_END.search(text) or len(joined) >= max_chars:
            flush()

    flush()
    return segments


def normalize_segments(segments, duration=None):
    """Sort, validate and de-duplicate subtitle segments."""

    normalized = []
    for segment in segments or []:
        try:
            start = float(segment['start'])
            end = float(segment['end'])
        except (KeyError, TypeError, ValueError):
            continue

        text = str(segment.get('text', '')).strip()
        if not text or end <= start:
            continue
        if duration is not None:
            if start >= duration:
                continue
            end = min(end, float(duration))
            if end <= start:
                continue

        normalized.append({'start': start, 'end': end, 'text': text})

    normalized.sort(key=lambda s: (s['start'], s['end']))

    deduplicated = []
    for segment in normalized:
        if deduplicated and segment == deduplicated[-1]:
            continue
        if deduplicated and segment['start'] < deduplicated[-1]['end']:
            # Keep subtitle order unambiguous; overlapping cues are not
            # reliable synchronization data.
            continue
        deduplicated.append(segment)
    return deduplicated


def segments_from_alignment(result, duration=None):
    """Convert a WhisperX alignment result into sentence-level segments."""

    segments = []
    for segment in (result or {}).get('segments', []):
        words = segment.get('words') or []
        mean_score = _mean_word_score(words)
        if mean_score is not None and mean_score < _MIN_SEGMENT_SCORE:
            # Whole passage aligned poorly; likely non-spoken reading markup.
            continue
        word_segments = _sentences_from_words(words) if words else []
        if word_segments:
            segments.extend(word_segments)
        elif segment.get('start') is not None and segment.get('end') is not None:
            segments.append(
                {
                    'start': segment['start'],
                    'end': segment['end'],
                    'text': segment.get('text', ''),
                }
            )

    return normalize_segments(segments, duration=duration)


def align_transcript(
    audio_path,
    text,
    *,
    language='en',
    device='auto',
    alignment_model=None,
    ffprobe='ffprobe',
):
    """Align existing reading text to narration audio using WhisperX.

    WhisperX is imported lazily; callers that only download audio never need
    the optional dependency. Only the alignment model is used, so the supplied
    reading text is not replaced by ASR output.
    """

    text = ' '.join(str(text or '').split())
    if not text:
        raise ValueError('refusing forced alignment with empty reading text')

    try:
        import whisperx
    except ImportError as exc:
        raise RuntimeError(
            'subtitle generation requires WhisperX; install it with '
            '`pip install whisperx` (CPU fallback) or `pip install "whisperx[fast]"`'
        ) from exc

    probe = probe_audio(audio_path, ffprobe=ffprobe)
    resolved_device = resolve_device(device)

    kwargs = {'language_code': language, 'device': resolved_device}
    if alignment_model:
        kwargs['model_name'] = alignment_model
    align_model, metadata = whisperx.load_align_model(**kwargs)

    audio = whisperx.load_audio(audio_path)
    result = whisperx.align(
        [
            {
                'start': 0.0,
                'end': probe['duration'],
                'text': text,
            }
        ],
        align_model,
        metadata,
        audio,
        resolved_device,
        return_char_alignments=False,
    )
    return segments_from_alignment(result, duration=probe['duration'])


def _srt_time(seconds):
    milliseconds = int(round(float(seconds) * 1000))
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return '%02d:%02d:%02d,%03d' % (hours, minutes, secs, milliseconds)


def write_srt(segments, path):
    """Write external SRT subtitles."""

    lines = []
    for i, segment in enumerate(normalize_segments(segments), 1):
        lines.extend(
            [
                str(i),
                '%s --> %s' % (_srt_time(segment['start']), _srt_time(segment['end'])),
                segment['text'].replace('\n', ' '),
                '',
            ]
        )
    with open(path, 'w', encoding='utf-8', newline='\n') as ofs:
        ofs.write('\n'.join(lines))
    return path


def _ass_time(seconds):
    centiseconds = int(round(float(seconds) * 100))
    hours, centiseconds = divmod(centiseconds, 360000)
    minutes, centiseconds = divmod(centiseconds, 6000)
    secs, centiseconds = divmod(centiseconds, 100)
    return '%d:%02d:%02d.%02d' % (hours, minutes, secs, centiseconds)


def write_ass(segments, path):
    """Write high-contrast, sentence-level ASS subtitles for VR players."""

    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,2,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    lines = [header.rstrip('\n')]
    for segment in normalize_segments(segments):
        raw = segment['text'].replace('\\', '\\\\')
        wrapped = []
        for paragraph in raw.split('\n'):
            wrapped.extend(
                textwrap.wrap(
                    paragraph,
                    width=60,
                    break_long_words=False,
                    break_on_hyphens=False,
                )
                or ['']
            )
        text = '\\N'.join(wrapped)
        lines.append(
            'Dialogue: 0,%s,%s,Default,,0,0,0,,%s'
            % (
                _ass_time(segment['start']),
                _ass_time(segment['end']),
                text,
            )
        )
    with open(path, 'w', encoding='utf-8', newline='\n') as ofs:
        ofs.write('\n'.join(lines) + '\n')
    return path


def generate_subtitles(
    audio_path,
    text,
    output_base,
    *,
    language='en',
    device='auto',
    alignment_model=None,
    ffprobe='ffprobe',
):
    """Align text and write ``.srt``/``.ass`` beside ``output_base``."""

    segments = align_transcript(
        audio_path,
        text,
        language=language,
        device=device,
        alignment_model=alignment_model,
        ffprobe=ffprobe,
    )
    if not segments:
        raise RuntimeError('forced alignment produced no reliably timed passages')

    srt_path = output_base + '.srt'
    ass_path = output_base + '.ass'
    write_srt(segments, srt_path)
    write_ass(segments, ass_path)
    return segments, (srt_path, ass_path)


def create_mp4(
    audio_path,
    output_path,
    *,
    ffmpeg='ffmpeg',
    ffprobe='ffprobe',
    background='black',
    resolution='640x360',
    video_bitrate='100k',
    audio_bitrate='128k',
):
    """Package narration audio in a lightweight H.264 MP4 for SKYBOX."""

    if shutil.which(ffmpeg) is None:
        raise RuntimeError('MP4 generation requires FFmpeg on PATH')

    probe = probe_audio(audio_path, ffprobe=ffprobe)
    if probe['codec'] in _COPYABLE_MP4_AUDIO_CODECS:
        audio_args = ['-c:a', 'copy']
    else:
        audio_args = ['-c:a', 'aac', '-b:a', audio_bitrate]

    cmd = [
        ffmpeg,
        '-y',
        '-hide_banner',
        '-loglevel',
        'error',
        '-f',
        'lavfi',
        '-t',
        '%.3f' % probe['duration'],
        '-i',
        'color=c=%s:s=%s:r=1' % (background, resolution),
        '-i',
        audio_path,
        '-map',
        '0:v:0',
        '-map',
        '1:a:0',
        '-c:v',
        'libx264',
        '-preset',
        'ultrafast',
        '-tune',
        'stillimage',
        '-pix_fmt',
        'yuv420p',
        '-b:v',
        video_bitrate,
        '-movflags',
        '+faststart',
    ] + audio_args + ['-shortest', output_path]

    logging.info('[create_mp4] %s', ' '.join(cmd))
    _run(cmd)
    return output_path
