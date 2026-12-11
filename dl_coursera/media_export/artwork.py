"""Artwork discovery, caching and deterministic image placement for Jellyfin."""

import logging
import os
import shutil
import struct
import subprocess

import requests

from . import naming

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif'}
_CONTENT_TYPE_EXTENSIONS = {
    'image/jpeg': '.jpg',
    'image/jpg': '.jpg',
    'image/png': '.png',
    'image/webp': '.webp',
    'image/bmp': '.bmp',
    'image/gif': '.gif',
}


def extension_for_path(path):
    extension = os.path.splitext(str(path or ''))[1].lower()
    return extension if extension in IMAGE_EXTENSIONS else ''


def image_size(path):
    """Return ``(width, height)`` for a PNG, JPEG or WebP image, else ``(0, 0)``."""

    try:
        with open(naming.fs_path(path), 'rb') as ifs:
            head = ifs.read(32)
            if head[:8] == b'\x89PNG\r\n\x1a\n':
                width, height = struct.unpack('>II', head[16:24])
                return int(width), int(height)
            if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
                return _webp_size(head, ifs)
            if head[:2] != b'\xff\xd8':
                return 0, 0
            data = head + ifs.read()
    except OSError:
        return 0, 0

    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
            height, width = struct.unpack('>HH', data[index + 5 : index + 9])
            return int(width), int(height)
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            index += 2
            continue
        length = struct.unpack('>H', data[index + 2 : index + 4])[0]
        index += 2 + length
    return 0, 0


def _webp_size(head, ifs):
    chunk = head[12:16]
    if chunk == b'VP8X':
        width = 1 + int.from_bytes(head[24:27], 'little')
        height = 1 + int.from_bytes(head[27:30], 'little')
        return width, height
    if chunk == b'VP8 ':
        data = head[20:30]
        if len(data) < 10 or data[3:6] != b'\x9d\x01\x2a':
            return 0, 0
        width, height = struct.unpack('<HH', data[6:10])
        return width & 0x3FFF, height & 0x3FFF
    if chunk == b'VP8L':
        if len(head) < 25 or head[20] != 0x2F:
            return 0, 0
        bits = int.from_bytes(head[21:25], 'little')
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return 0, 0


MIN_POSTER_EDGE = 400
MIN_FANART_WIDTH = 800


def is_portrait(path):
    width, height = image_size(path)
    return bool(width and height and height >= width * 1.1)


def is_square(path):
    width, height = image_size(path)
    return bool(width and height and 0.85 <= float(height) / float(width) <= 1.15)


def is_landscape(path):
    width, height = image_size(path)
    return bool(width and height and width >= height * 1.3)


def suitable_poster(path):
    """A square or portrait image with enough pixels for a library poster."""

    if not extension_for_path(path) or not (is_portrait(path) or is_square(path)):
        return False
    width, height = image_size(path)
    return min(width, height) >= MIN_POSTER_EDGE


def suitable_fanart(path):
    if not extension_for_path(path) or not is_landscape(path):
        return False
    width, _height = image_size(path)
    return width >= MIN_FANART_WIDTH


def suitable_backdrop(path):
    """A high-resolution image usable for a Jellyfin backdrop.

    Coursera only publishes square course ``promoPhoto`` artwork for most
    courses; a large square image is a better backdrop than no backdrop.
    """

    if not extension_for_path(path):
        return False
    width, height = image_size(path)
    if not width or not height:
        return False
    if width >= height * 1.3:
        return width >= MIN_FANART_WIDTH
    return min(width, height) >= MIN_FANART_WIDTH


def suitable_season_poster(path):
    return suitable_poster(path)


def _atomic_copy(source, destination):
    os.makedirs(naming.fs_path(os.path.dirname(destination)), exist_ok=True)
    temporary = destination + '.part'
    shutil.copyfile(naming.fs_path(source), naming.fs_path(temporary))
    os.replace(naming.fs_path(temporary), naming.fs_path(destination))


def copy_image(source, destination):
    """Copy artwork byte-for-byte; returns ``kept`` or ``exported``."""

    if os.path.exists(naming.fs_path(destination)):
        if _same_bytes(source, destination):
            return 'kept'
        return 'conflict'
    _atomic_copy(source, destination)
    return 'exported'


def _same_bytes(left, right):
    try:
        if os.path.getsize(naming.fs_path(left)) != os.path.getsize(
            naming.fs_path(right)
        ):
            return False
        with open(naming.fs_path(left), 'rb') as ifs_left:
            with open(naming.fs_path(right), 'rb') as ifs_right:
                while True:
                    chunk = ifs_left.read(1024 * 1024)
                    if chunk != ifs_right.read(1024 * 1024):
                        return False
                    if not chunk:
                        return True
    except OSError:
        return False


def download_image(url, destination, *, timeout=60):
    """Download one public image deterministically; never overwrites silently."""

    if not url:
        return None
    if os.path.exists(naming.fs_path(destination)):
        return destination
    try:
        with requests.get(url, stream=True, timeout=timeout) as response:
            response.raise_for_status()
            content_type = (
                response.headers.get('Content-Type', '').split(';')[0].strip().lower()
            )
            extension = _CONTENT_TYPE_EXTENSIONS.get(content_type)
            if extension is None:
                extension = extension_for_path(url) or '.jpg'
            if extension != extension_for_path(destination):
                destination = os.path.splitext(destination)[0] + extension
            if os.path.exists(naming.fs_path(destination)):
                return destination
            os.makedirs(naming.fs_path(os.path.dirname(destination)), exist_ok=True)
            temporary = destination + '.part'
            with open(naming.fs_path(temporary), 'wb') as ofs:
                for chunk in response.iter_content(64 * 1024):
                    if chunk:
                        ofs.write(chunk)
            if os.path.getsize(naming.fs_path(temporary)) == 0:
                os.remove(naming.fs_path(temporary))
                return None
            os.replace(naming.fs_path(temporary), naming.fs_path(destination))
            return destination
    except (OSError, requests.RequestException) as exc:
        logging.warning('[artwork] cannot download %s: %s', url, exc)
        return None


def cache_remote_image(url, cache_dir, key):
    """Download an image into the artwork cache keyed by a stable name."""

    if not url:
        return None
    extension = extension_for_path(url) or '.jpg'
    return download_image(url, os.path.join(cache_dir, key + extension))


def first_suitable(paths, predicate):
    for path in paths:
        if path and os.path.isfile(naming.fs_path(path)) and predicate(path):
            return path
    return None


def _probe_duration(path, ffprobe='ffprobe'):
    try:
        result = subprocess.run(
            [
                ffprobe,
                '-v',
                'error',
                '-show_entries',
                'format=duration',
                '-of',
                'default=noprint_wrappers=1:nokey=1',
                naming.fs_path(path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return float(result.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def extract_thumbnail(media_path, destination, *, ffmpeg='ffmpeg', ffprobe='ffprobe'):
    """Extract one representative frame, preferring a point inside the video."""

    if os.path.exists(naming.fs_path(destination)):
        return 'kept'
    duration = _probe_duration(media_path, ffprobe=ffprobe)
    positions = [0.0]
    if duration and duration > 8:
        positions.insert(0, min(5.0, duration * 0.25))
    os.makedirs(naming.fs_path(os.path.dirname(destination)), exist_ok=True)
    temporary = destination + '.part.jpg'
    last_error = None
    for position in positions:
        command = [
            ffmpeg,
            '-y',
            '-hide_banner',
            '-loglevel',
            'error',
            '-ss',
            '%.3f' % position,
            '-i',
            naming.fs_path(media_path),
            '-frames:v',
            '1',
            '-q:v',
            '3',
            naming.fs_path(temporary),
        ]
        try:
            subprocess.run(command, capture_output=True, check=True)
            if os.path.getsize(naming.fs_path(temporary)) == 0:
                raise OSError('empty thumbnail')
        except (OSError, subprocess.SubprocessError) as exc:
            last_error = exc
            try:
                os.remove(naming.fs_path(temporary))
            except OSError:
                pass
            continue
        os.replace(naming.fs_path(temporary), naming.fs_path(destination))
        return 'exported'
    logging.warning('[artwork] thumbnail failed for %s: %s', media_path, last_error)
    return 'failed'
