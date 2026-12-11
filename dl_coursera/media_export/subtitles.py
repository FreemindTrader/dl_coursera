"""Subtitle discovery, association and language metadata."""

import os
import re
from dataclasses import dataclass

from . import naming

SUBTITLE_EXTENSIONS = {'.srt', '.ass', '.vtt'}
_LANGUAGE = re.compile(r'^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$')

_LANGUAGE_NAMES = {
    'en': 'English',
    'zh': 'Chinese',
    'zh-cn': 'Chinese (Simplified)',
    'zh-tw': 'Chinese (Traditional)',
    'es': 'Spanish',
    'fr': 'French',
    'de': 'German',
    'pt': 'Portuguese',
    'pt-br': 'Portuguese (Brazil)',
    'ja': 'Japanese',
    'ko': 'Korean',
    'ru': 'Russian',
    'it': 'Italian',
    'ar': 'Arabic',
    'hi': 'Hindi',
    'nl': 'Dutch',
    'pl': 'Polish',
    'tr': 'Turkish',
}

_MUX_LANGUAGES = {
    'en': 'eng',
    'zh': 'zho',
    'zh-cn': 'zho',
    'zh-tw': 'zho',
    'es': 'spa',
    'fr': 'fra',
    'de': 'deu',
    'pt': 'por',
    'pt-br': 'por',
    'ja': 'jpn',
    'ko': 'kor',
    'ru': 'rus',
    'it': 'ita',
    'ar': 'ara',
    'hi': 'hin',
    'nl': 'nld',
    'pl': 'pol',
    'tr': 'tur',
    'sv': 'swe',
    'da': 'dan',
    'no': 'nor',
    'fi': 'fin',
    'cs': 'ces',
    'el': 'ell',
    'he': 'heb',
    'hu': 'hun',
    'id': 'ind',
    'th': 'tha',
    'uk': 'ukr',
    'vi': 'vie',
    'ro': 'ron',
    'sk': 'slk',
}


@dataclass(frozen=True)
class Subtitle:
    path: str
    format: str
    language: str | None

    @property
    def mux_language(self):
        if not self.language:
            return 'und'
        return _MUX_LANGUAGES.get(self.language, self.language[:3])

    @property
    def title(self):
        if not self.language:
            return 'Subtitles'
        return _LANGUAGE_NAMES.get(self.language, self.language.upper())


def normalize_language(value):
    if not value:
        return None
    code = value.strip().lower().replace('_', '-')
    if not _LANGUAGE.match(code):
        return None
    return code


def discover(media_path):
    """Return subtitles that belong to ``media_path`` in the same directory."""

    directory = os.path.dirname(os.path.abspath(media_path))
    stem = os.path.splitext(os.path.basename(media_path))[0]
    found = {}
    try:
        entries = sorted(os.listdir(naming.fs_path(directory)))
    except OSError:
        return []

    for name in entries:
        extension = os.path.splitext(name)[1].lower()
        if extension not in SUBTITLE_EXTENSIONS:
            continue
        path = os.path.join(directory, name)
        if not os.path.isfile(naming.fs_path(path)):
            continue
        sub_stem = os.path.splitext(name)[0]
        if sub_stem == stem:
            language = None
        elif sub_stem.startswith(stem + '.'):
            language = normalize_language(sub_stem[len(stem) + 1 :])
            if language is None:
                continue
        else:
            continue

        item = Subtitle(path=path, format=extension.lstrip('.'), language=language)
        found.setdefault((item.language, item.format), item)

    return sorted(
        found.values(),
        key=lambda item: (item.language or '', item.format, item.path.lower()),
    )


def external_leaf(season, episode, title, subtitle, parent):
    suffix = ''
    if subtitle.language:
        suffix = '.' + naming.sanitize_component(
            subtitle.language.replace('/', '-'), fallback='und'
        ).replace(' ', '-')
    return naming.episode_title(
        season, episode, title, suffix + '.' + subtitle.format, parent
    )
