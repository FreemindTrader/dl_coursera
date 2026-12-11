"""MKV subtitle muxing through MKVToolNix, with an FFmpeg fallback."""

import logging
import os
import shutil
import subprocess

from . import naming


class MuxError(RuntimeError):
    pass


def find_mkvmerge(preferred=None):
    return shutil.which(preferred or 'mkvmerge')


def find_ffmpeg(preferred=None):
    return shutil.which(preferred or 'ffmpeg')


def build_mkvmerge_command(mkvmerge, media_path, subtitles, output_path):
    command = [
        mkvmerge,
        '-o',
        naming.fs_path(output_path),
        naming.fs_path(media_path),
    ]
    for index, subtitle in enumerate(subtitles):
        command.extend(
            [
                '--language',
                '0:' + subtitle.mux_language,
                '--track-name',
                '0:' + subtitle.title,
                '--default-track-flag',
                '0:' + ('1' if index == 0 else '0'),
                naming.fs_path(subtitle.path),
            ]
        )
    return command


def build_ffmpeg_command(ffmpeg, media_path, subtitles, output_path):
    command = [
        ffmpeg,
        '-y',
        '-hide_banner',
        '-loglevel',
        'error',
        '-i',
        naming.fs_path(media_path),
    ]
    for subtitle in subtitles:
        command.extend(['-i', naming.fs_path(subtitle.path)])

    command.extend(['-map', '0'])
    for index in range(len(subtitles)):
        command.extend(['-map', '%d:0' % (index + 1)])

    # Stream-copy video and audio; convert only subtitle codecs the Matroska
    # muxer cannot take directly (WebVTT).
    command.extend(['-c', 'copy'])
    for index, subtitle in enumerate(subtitles):
        if subtitle.format == 'vtt':
            command.extend(['-c:s:%d' % index, 'srt'])
        command.extend(
            [
                '-metadata:s:s:%d' % index,
                'language=' + subtitle.mux_language,
                '-metadata:s:s:%d' % index,
                'title=' + subtitle.title,
            ]
        )
    for index in range(len(subtitles)):
        command.extend(
            ['-disposition:s:%d' % index, 'default' if index == 0 else '0']
        )
    command.extend(['-f', 'matroska', naming.fs_path(output_path)])
    return command


def _run(command, timeout=3600):
    logging.info('[media-export] %s', ' '.join(command))
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout or '').strip()
        raise MuxError(
            '%s exited with %d: %s'
            % (os.path.basename(command[0]), completed.returncode, message[-800:])
        )
    return completed


def mux(
    media_path,
    subtitles,
    output_path,
    *,
    mkvmerge=None,
    ffmpeg=None,
    timeout=3600,
):
    """Mux external subtitles into a new MKV without re-encoding media."""

    if not subtitles:
        raise MuxError('no subtitles to mux')
    if not os.path.isfile(naming.fs_path(media_path)):
        raise MuxError('media file is missing: %s' % media_path)
    for subtitle in subtitles:
        if not os.path.isfile(naming.fs_path(subtitle.path)):
            raise MuxError('subtitle file is missing: %s' % subtitle.path)

    os.makedirs(naming.fs_path(os.path.dirname(output_path)), exist_ok=True)
    temporary = output_path + '.part' + os.path.splitext(output_path)[1]

    mkvmerge_path = find_mkvmerge(mkvmerge)
    ffmpeg_path = find_ffmpeg(ffmpeg)
    errors = []

    if mkvmerge_path:
        try:
            _run(
                build_mkvmerge_command(
                    mkvmerge_path, media_path, subtitles, temporary
                ),
                timeout=timeout,
            )
            tool = 'mkvmerge'
        except (MuxError, OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            logging.warning(
                '[media-export] mkvmerge failed; trying FFmpeg: %s', exc
            )
            tool = None
    else:
        tool = None

    if tool is None:
        if not ffmpeg_path:
            raise MuxError(
                'subtitle muxing requires mkvmerge or ffmpeg on PATH'
                + ('; mkvmerge error: %s' % errors[-1] if errors else '')
            )
        try:
            _run(
                build_ffmpeg_command(ffmpeg_path, media_path, subtitles, temporary),
                timeout=timeout,
            )
            tool = 'ffmpeg'
        except (MuxError, OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            try:
                os.remove(naming.fs_path(temporary))
            except OSError:
                pass
            raise MuxError('subtitle muxing failed: %s' % '; '.join(errors)) from exc

    if not os.path.isfile(naming.fs_path(temporary)):
        try:
            os.remove(naming.fs_path(temporary))
        except OSError:
            pass
        raise MuxError('muxer reported success but produced no file')

    os.replace(naming.fs_path(temporary), naming.fs_path(output_path))
    return {'tool': tool, 'path': output_path}
