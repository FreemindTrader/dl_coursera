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

_COPYABLE_MP4_AUDIO_CODECS = frozenset({'aac', 'alac', 'mp3'})
_MP4_FRAME_RATE = 25
_SENTENCE_END = re.compile(r'[.!?…]+["\')\]]*$')
_CLAUSE_END = re.compile(r'[,;:—–]+["\')\]]*$')
_PUNCTUATION_SPACE = re.compile(r'\s+([,.;:!?…%"\')\]])')
_MIN_SENTENCE_SCORE = 0.5
_MAX_CUE_CHARS = 84
_MAX_CUE_DURATION = 7.0
_CUE_WRAP_WIDTH = 42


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


def _word_score(word):
    try:
        return float(word.get('score', 1.0))
    except (TypeError, ValueError):
        return None


def _word_timing(word):
    """Return ``(start, end)`` only when both values are usable.

    Values are never invented here: a missing or reversed timestamp simply
    leaves the word untimed so the caller can keep its text without pretending
    to know when it was spoken.
    """

    try:
        start = float(word['start'])
        end = float(word['end'])
    except (KeyError, TypeError, ValueError):
        return None, None
    if start < 0 or end <= start:
        return None, None
    return start, end


def _join_words(words):
    text = ' '.join(words)
    text = _PUNCTUATION_SPACE.sub(r'\1', text)
    return text.strip()


def _sentence_tokens(words):
    """Split aligned words into sentences without discarding any text."""

    sentences = []
    current = []
    for word in words:
        text = _clean_word(word)
        if not text:
            continue
        start, end = _word_timing(word)
        current.append(
            {
                'text': text,
                'start': start,
                'end': end,
                'score': _word_score(word),
            }
        )
        if _SENTENCE_END.search(text):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return sentences


def _tokens_text(tokens):
    return _join_words([t['text'] for t in tokens])


def _tokens_span(tokens):
    starts = [t['start'] for t in tokens if t['start'] is not None]
    ends = [t['end'] for t in tokens if t['end'] is not None]
    if not starts or not ends:
        return None, None
    return starts[0], ends[-1]


def _clauses(tokens):
    clauses = []
    current = []
    for token in tokens:
        current.append(token)
        if _CLAUSE_END.search(token['text']):
            clauses.append(current)
            current = []
    if current:
        clauses.append(current)
    return clauses


def _hard_split(tokens, max_chars, max_duration):
    """Split tokens at word boundaries when a clause is still too long."""

    chunks = []
    current = []
    for token in tokens:
        trial = current + [token]
        start, end = _tokens_span(trial)
        too_long = len(_tokens_text(trial)) > max_chars
        too_slow = (
            start is not None
            and end is not None
            and (end - start) > max_duration
        )
        if current and (too_long or too_slow):
            chunks.append(current)
            current = [token]
        else:
            current = trial
    if current:
        chunks.append(current)
    return chunks


def _cue_chunks(
    tokens,
    max_chars=_MAX_CUE_CHARS,
    max_duration=_MAX_CUE_DURATION,
):
    """Group tokens into readable cues using real word timings only."""

    merged = []
    current = []
    for clause in _clauses(tokens):
        if len(_tokens_text(clause)) > max_chars:
            pieces = _hard_split(clause, max_chars, max_duration)
        else:
            pieces = [clause]

        for piece in pieces:
            if not current:
                current = piece
                continue
            trial = current + piece
            start, end = _tokens_span(trial)
            duration = end - start if start is not None and end is not None else None
            fits = len(_tokens_text(trial)) <= max_chars and (
                duration is None or duration <= max_duration
            )
            if fits:
                current = trial
            else:
                merged.append(current)
                current = piece
    if current:
        merged.append(current)
    return merged


def _segments_from_sentences(sentences, duration=None):
    """Build cues from sentences, preserving every original word."""

    stats = {
        'sentences': 0,
        'source_words': 0,
        'timed_words': 0,
        'untimed_words': 0,
        'aligned_sentences': 0,
        'partial_sentences': 0,
        'unresolved_sentences': [],
        'cues': 0,
        'max_cue_duration': 0.0,
    }

    cues = []
    previous_end = None

    for tokens in sentences:
        text = _tokens_text(tokens)
        if not text:
            continue

        stats['sentences'] += 1
        stats['source_words'] += len(tokens)
        timed = [t for t in tokens if t['start'] is not None]
        stats['timed_words'] += len(timed)
        stats['untimed_words'] += len(tokens) - len(timed)

        if not timed:
            stats['unresolved_sentences'].append(
                {'text': text, 'reason': 'no aligned word timestamps'}
            )
            continue

        scores = [t['score'] for t in tokens if t['score'] is not None]
        mean_score = sum(scores) / len(scores) if scores else None
        if mean_score is not None and mean_score < _MIN_SENTENCE_SCORE:
            stats['unresolved_sentences'].append(
                {
                    'text': text,
                    'reason': 'low alignment confidence (%.2f)' % mean_score,
                }
            )
            continue

        if len(timed) < len(tokens):
            stats['partial_sentences'] += 1
        else:
            stats['aligned_sentences'] += 1

        carry_text = []
        for chunk in _cue_chunks(tokens):
            start, end = _tokens_span(chunk)
            chunk_text = _tokens_text(chunk)

            if carry_text:
                chunk_text = _join_words(carry_text + [chunk_text])
                carry_text = []

            if start is None:
                # No word in this chunk received a timestamp. Keep its text
                # attached to the next timed chunk instead of dropping it.
                carry_text = [chunk_text]
                continue

            if previous_end is not None and start < previous_end:
                start = previous_end
            if duration is not None:
                end = min(end, float(duration))
            if end <= start:
                if cues:
                    cues[-1]['text'] = _join_words([cues[-1]['text'], chunk_text])
                else:
                    carry_text = [chunk_text]
                continue

            cues.append({'start': start, 'end': end, 'text': chunk_text})
            previous_end = end

        if carry_text:
            if cues:
                cues[-1]['text'] = _join_words([cues[-1]['text']] + carry_text)
            else:
                stats['unresolved_sentences'].append(
                    {'text': text, 'reason': 'no usable cue boundary'}
                )

    segments = normalize_segments(cues, duration=duration)
    stats['cues'] = len(segments)
    if segments:
        stats['max_cue_duration'] = round(
            max(s['end'] - s['start'] for s in segments), 3
        )
    if stats['source_words']:
        stats['coverage'] = round(
            stats['timed_words'] / stats['source_words'], 4
        )
    else:
        stats['coverage'] = 0.0
    return segments, stats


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


def segments_from_alignment(result, duration=None, return_stats=False):
    """Convert a WhisperX alignment result into sentence-level segments.

    Every aligned word is retained, including words whose alignment score is
    low or which received no timestamp. Confidence decides whether a whole
    sentence is trustworthy, never whether a word survives.
    """

    words = []
    for segment in (result or {}).get('segments', []):
        segment_words = segment.get('words') or []
        if segment_words:
            words.extend(segment_words)
            continue

        # Some WhisperX versions return timing without word entries. Keep the
        # passage text only when the aligner supplied boundaries for it.
        text = str(segment.get('text') or '').strip()
        if not text:
            continue
        start, end = _word_timing(segment)
        words.append(
            {
                'text': text,
                'start': start,
                'end': end,
                'score': None,
            }
        )

    segments, stats = _segments_from_sentences(
        _sentence_tokens(words), duration=duration
    )
    if return_stats:
        return segments, stats
    return segments


def align_transcript(
    audio_path,
    text,
    *,
    language='en',
    device='auto',
    alignment_model=None,
    ffprobe='ffprobe',
    return_stats=False,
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
    return segments_from_alignment(
        result, duration=probe['duration'], return_stats=return_stats
    )


def _srt_time(seconds):
    milliseconds = int(round(float(seconds) * 1000))
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return '%02d:%02d:%02d,%03d' % (hours, minutes, secs, milliseconds)


def _wrap_cue_text(text, width=_CUE_WRAP_WIDTH, max_lines=2):
    """Wrap cue text into one or two readable lines without losing words."""

    text = ' '.join(str(text or '').split())
    if not text:
        return ['']

    lines = textwrap.wrap(
        text,
        width=width,
        break_long_words=False,
        break_on_hyphens=False,
    ) or ['']
    if len(lines) > max_lines:
        wider = max(width, len(text) // max_lines + 2)
        lines = textwrap.wrap(
            text,
            width=wider,
            break_long_words=False,
            break_on_hyphens=False,
        ) or lines
        if len(lines) > max_lines:
            lines = lines[: max_lines - 1] + [' '.join(lines[max_lines - 1 :])]
    return lines


def write_srt(segments, path):
    """Write external SRT subtitles."""

    lines = []
    for i, segment in enumerate(normalize_segments(segments), 1):
        lines.extend(
            [
                str(i),
                '%s --> %s' % (_srt_time(segment['start']), _srt_time(segment['end'])),
                '\n'.join(_wrap_cue_text(segment['text'])),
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
Style: Default,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,2,60,60,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    lines = [header.rstrip('\n')]
    for segment in normalize_segments(segments):
        text = '\\N'.join(
            line.replace('\\', '\\\\') for line in _wrap_cue_text(segment['text'])
        )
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
    report_path=None,
    return_stats=False,
):
    """Align text and write ``.srt``/``.ass`` beside ``output_base``."""

    segments, stats = align_transcript(
        audio_path,
        text,
        language=language,
        device=device,
        alignment_model=alignment_model,
        ffprobe=ffprobe,
        return_stats=True,
    )
    if not segments:
        raise RuntimeError(
            'forced alignment produced no reliably timed passages'
        )

    srt_path = output_base + '.srt'
    ass_path = output_base + '.ass'
    write_srt(segments, srt_path)
    write_ass(segments, ass_path)

    if report_path:
        with open(report_path, 'w', encoding='utf-8') as ofs:
            json.dump(stats, ofs, indent=2, ensure_ascii=False)

    if return_stats:
        return segments, (srt_path, ass_path), stats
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
    duration = float(probe['duration'])
    copy_audio = probe['codec'] in _COPYABLE_MP4_AUDIO_CODECS

    def build(copy):
        audio_args = (
            ['-c:a', 'copy']
            if copy
            else ['-c:a', 'aac', '-b:a', audio_bitrate]
        )
        # The colour source must outlast the audio so ``-shortest`` ends on the
        # audio boundary; at 25 fps the last frame still covers the narration.
        return [
            ffmpeg,
            '-y',
            '-hide_banner',
            '-loglevel',
            'error',
            '-f',
            'lavfi',
            '-t',
            '%.3f' % (duration + 1.0),
            '-i',
            'color=c=%s:s=%s:r=%d'
            % (background, resolution, _MP4_FRAME_RATE),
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

    cmd = build(copy_audio)
    logging.info('[create_mp4] %s', ' '.join(cmd))
    try:
        _run(cmd)
    except subprocess.CalledProcessError:
        if not copy_audio:
            raise
        logging.warning(
            '[create_mp4] muxing audio without transcoding failed; '
            'retrying with AAC'
        )
        cmd = build(False)
        logging.info('[create_mp4] %s', ' '.join(cmd))
        _run(cmd)
    return output_path
