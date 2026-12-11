"""Cross-platform filename handling for the media-library exporter."""

import os
import re
import unicodedata

NAME_MAX_BYTES = 255
WINDOWS_PATH_MAX = 260

_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE = re.compile(r'\s+')
_PREFIX = re.compile(r'^\s*\d+\s*@\s*')
_PART = re.compile(r'\s*\(part\s+\d+\)\s*$', re.IGNORECASE)

_RESERVED_NAMES = {
    'con',
    'prn',
    'aux',
    'nul',
    *(f'com{i}' for i in range(1, 10)),
    *(f'lpt{i}' for i in range(1, 10)),
}


def byte_len(value):
    """Return the UTF-8 byte length used by common filesystems."""

    return len(str(value).encode('utf-8', 'surrogatepass'))


def fs_path(path):
    r"""Return a path usable for operations on long Windows paths."""

    if os.name != 'nt':
        return path
    absolute = os.path.abspath(path)
    if absolute.startswith('\\\\?\\') or len(absolute) < 240:
        return absolute
    if absolute.startswith('\\\\'):
        return '\\\\?\\UNC\\' + absolute[2:]
    return '\\\\?\\' + absolute


def _truncate_bytes(value, limit, keep='head'):
    if limit <= 0:
        return ''
    encoded = value.encode('utf-8', 'surrogatepass')
    if len(encoded) <= limit:
        return value
    if keep == 'tail':
        encoded = encoded[-limit:]
    else:
        encoded = encoded[:limit]
    return encoded.decode('utf-8', 'ignore')


def sanitize_component(value, fallback='Untitled'):
    """Make one path component safe for Windows, Linux and SMB shares."""

    text = unicodedata.normalize('NFC', str(value or ''))
    text = _INVALID_CHARS.sub(' ', text)
    text = ''.join(ch for ch in text if ch.isprintable())
    text = _WHITESPACE.sub(' ', text).strip(' .')
    if not text:
        text = fallback
    first = text.split('.', 1)[0].casefold()
    if first in _RESERVED_NAMES:
        text = '_' + text
    return text


def humanize_slug(value):
    """Derive a readable title from a downloader directory or file stem."""

    text = _PREFIX.sub('', str(value or ''))
    text = _PART.sub('', text)
    text = text.replace('-', ' ').replace('_', ' ')
    text = _WHITESPACE.sub(' ', text).strip(' .')
    if not text:
        return ''
    words = []
    for word in text.split(' '):
        if word.isupper() and len(word) > 1:
            words.append(word)
        elif word[:1].isalpha():
            words.append(word[:1].upper() + word[1:])
        else:
            words.append(word)
    return ' '.join(words)


def fit_leaf(parent, stem, suffix):
    r"""Fit ``stem + suffix`` into one component and the Windows path limit."""

    budget = NAME_MAX_BYTES
    if os.name == 'nt':
        parent_text = str(parent)
        if not parent_text.startswith('\\\\?\\'):
            room = WINDOWS_PATH_MAX - len(parent_text) - 1
            budget = min(budget, max(room, 0))

    suffix_bytes = byte_len(suffix)
    stem_budget = budget - suffix_bytes
    if stem_budget <= 0:
        return _truncate_bytes(stem + suffix, budget)
    if byte_len(stem) <= stem_budget:
        return stem + suffix

    ellipsis = '...'
    if stem_budget <= len(ellipsis) + 4:
        return _truncate_bytes(stem, stem_budget) + suffix
    side = (stem_budget - len(ellipsis)) // 2
    head = _truncate_bytes(stem, side)
    tail = _truncate_bytes(stem, side, keep='tail')
    return head + ellipsis + tail + suffix


def episode_title(season, episode, title, suffix, parent):
    """Build ``S01E01 - Title.ext`` within the destination budget."""

    clean = sanitize_component(title, fallback='Untitled')
    prefix = 'S%02dE%02d - ' % (season, episode)
    return fit_leaf(parent, prefix + clean, suffix)


def unique_leaf(directory, leaf, used):
    """Return a deterministic collision-free leaf name.

    ``used`` is a case-insensitive set shared by all planned output names.
    Existing files in ``directory`` are added by the caller.
    """

    stem, suffix = os.path.splitext(leaf)
    candidate = leaf
    index = 2
    while candidate.casefold() in used:
        candidate = fit_leaf(directory, '%s (%d)' % (stem, index), suffix)
        index += 1
    used.add(candidate.casefold())
    return candidate


def listed_children(directory):
    """Return case-folded names already present in a directory."""

    try:
        return {name.casefold() for name in os.listdir(fs_path(directory))}
    except OSError:
        return set()


def ensure_relative(destination, start):
    """Return a POSIX-style relative path safe for HTML attributes."""

    return os.path.relpath(destination, start).replace(os.sep, '/')
