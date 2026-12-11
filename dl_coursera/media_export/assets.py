"""Supplementary asset discovery, dependency preservation and HTML rewriting."""

import logging
import os
import re
from dataclasses import dataclass, field

from . import naming

MEDIA_EXTENSIONS = {'.mp4', '.mkv', '.webm', '.m4v', '.mov', '.avi'}
SUBTITLE_EXTENSIONS = {'.srt', '.ass', '.vtt'}
IGNORED_DIRECTORIES = {'.cache', 'resource', 'references', '__pycache__', 'assets'}
IGNORED_FILES = {'playlist.m3u', '.ds_store', 'thumbs.db'}

_ATTRIBUTE = re.compile(
    r'(?P<prefix>\b(?:src|href)\s*=\s*)(?P<quote>["\'])(?P<value>[^"\']+)(?P=quote)',
    re.IGNORECASE,
)
_SCHEME = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//|#)', re.IGNORECASE)


@dataclass
class AssetCopy:
    source: str
    destination: str
    rewrite_html: bool = False
    rewrite_map: dict = field(default_factory=dict)

    @property
    def size(self):
        try:
            return os.path.getsize(naming.fs_path(self.source))
        except OSError:
            return 0


class Allocator:
    def __init__(self):
        self._used = {}
        self._allocated = {}

    def allocate(self, destination):
        key = os.path.normcase(os.path.abspath(destination))
        if key in self._allocated:
            return self._allocated[key]
        directory = os.path.dirname(destination)
        used = self._used.setdefault(directory, set())
        leaf = naming.unique_leaf(directory, os.path.basename(destination), used)
        allocated = os.path.join(directory, leaf)
        self._allocated[key] = allocated
        return allocated


def _is_asset(path):
    name = os.path.basename(path)
    if name.startswith('.') or name.endswith('.part'):
        return False
    if name.casefold() in IGNORED_FILES:
        return False
    extension = os.path.splitext(name)[1].lower()
    return extension not in MEDIA_EXTENSIONS | SUBTITLE_EXTENSIONS


def _within(path, root):
    try:
        return os.path.commonpath(
            [os.path.abspath(path), os.path.abspath(root)]
        ) == os.path.abspath(root)
    except ValueError:
        return False


def plan_assets(episode_dir, assets_dir, course_dir, allocator=None, shared_resources=None):
    """Plan copies for one episode's supplementary files.

    HTML files are copied with rewritten links to copied dependencies; the
    original archive is never modified.
    """

    allocator = allocator or Allocator()
    copies = {}
    html_files = []

    try:
        names = sorted(os.listdir(naming.fs_path(episode_dir)))
    except OSError:
        return []

    for name in names:
        source = os.path.join(episode_dir, name)
        if not os.path.isfile(naming.fs_path(source)) or not _is_asset(source):
            continue
        destination = allocator.allocate(
            os.path.join(assets_dir, naming.sanitize_component(name))
        )
        if os.path.splitext(name)[1].lower() == '.html':
            html_files.append((source, destination))
            continue
        copies[os.path.normcase(os.path.abspath(destination))] = AssetCopy(
            source=source, destination=destination
        )

    for html_path, html_destination in html_files:
        rewrite_map = {}
        for source, destination, value in _html_dependencies(
            html_path, assets_dir, course_dir, allocator, shared_resources
        ):
            key = os.path.normcase(os.path.abspath(destination))
            copies.setdefault(
                key, AssetCopy(source=source, destination=destination)
            )
            rewrite_map[value] = naming.ensure_relative(destination, assets_dir)
        copies[os.path.normcase(os.path.abspath(html_destination))] = AssetCopy(
            source=html_path,
            destination=html_destination,
            rewrite_html=bool(rewrite_map),
            rewrite_map=rewrite_map,
        )

    return sorted(copies.values(), key=lambda item: item.destination.casefold())


def _html_dependencies(html_path, assets_dir, course_dir, allocator, shared_resources=None):
    try:
        with open(naming.fs_path(html_path), encoding='UTF-8', errors='replace') as ifs:
            text = ifs.read()
    except OSError as exc:
        logging.warning('[media-export] cannot read HTML %s: %s', html_path, exc)
        return []

    source_dir = os.path.dirname(html_path)
    dependencies = []
    seen = set()
    for match in _ATTRIBUTE.finditer(text):
        value = match.group('value').strip()
        if not value or _SCHEME.match(value):
            continue
        cleaned = value.split('#', 1)[0].split('?', 1)[0]
        if not cleaned or cleaned.startswith('/'):
            continue
        resolved = os.path.normpath(os.path.join(source_dir, cleaned))
        if not _within(resolved, course_dir):
            continue
        if not os.path.isfile(naming.fs_path(resolved)):
            logging.warning(
                '[media-export] HTML dependency is missing: %s -> %s',
                html_path,
                value,
            )
            continue
        if os.path.splitext(resolved)[1].lower() == '.html':
            logging.warning(
                '[media-export] cross-page HTML link is not exported: %s -> %s',
                html_path,
                value,
            )
            continue

        relative = os.path.relpath(resolved, course_dir)
        parts = relative.split(os.sep)
        if parts and parts[0].casefold() == 'resource' and shared_resources:
            destination = os.path.join(shared_resources, relative)
        elif os.path.normcase(os.path.abspath(os.path.dirname(resolved))) == (
            os.path.normcase(os.path.abspath(source_dir))
        ):
            destination = os.path.join(
                assets_dir, naming.sanitize_component(os.path.basename(resolved))
            )
        elif parts and parts[0].casefold() == 'resource':
            destination = os.path.join(assets_dir, '_resources', relative)
        else:
            destination = os.path.join(assets_dir, '_resources', relative)
        destination = allocator.allocate(destination)

        key = os.path.normcase(os.path.abspath(destination))
        if key in seen:
            continue
        seen.add(key)
        dependencies.append((resolved, destination, value))
    return dependencies


def plan_resource_tree(course_dir, show_dir, allocator=None):
    """Copy the downloader's shared ``resource`` tree once per show."""

    source_root = os.path.join(course_dir, 'resource')
    if not os.path.isdir(naming.fs_path(source_root)):
        return []
    allocator = allocator or Allocator()
    destination_root = os.path.join(show_dir, 'Assets', '_resources', 'resource')
    copies = []
    for root, directories, files in os.walk(naming.fs_path(source_root)):
        directories.sort()
        for name in sorted(files):
            source = os.path.join(root, name)
            relative = os.path.relpath(source, source_root)
            destination = allocator.allocate(
                os.path.join(destination_root, relative)
            )
            copies.append(AssetCopy(source=source, destination=destination))
    return copies


def plan_loose_assets(directory, destination_dir, allocator=None):
    """Plan non-media files that sit directly in a module directory."""

    allocator = allocator or Allocator()
    copies = []
    try:
        names = sorted(os.listdir(naming.fs_path(directory)))
    except OSError:
        return []
    for name in names:
        source = os.path.join(directory, name)
        if not os.path.isfile(naming.fs_path(source)) or not _is_asset(source):
            continue
        destination = allocator.allocate(
            os.path.join(destination_dir, naming.sanitize_component(name))
        )
        copies.append(AssetCopy(source=source, destination=destination))
    return copies


def write_rewritten(source, destination, rewrite_map):
    """Copy an HTML file to ``destination`` with local links rewritten."""

    try:
        with open(naming.fs_path(source), encoding='UTF-8', errors='replace') as ifs:
            text = ifs.read()
    except OSError as exc:
        raise OSError('cannot read HTML source %s: %s' % (source, exc)) from exc

    def replace(match):
        value = match.group('value')
        new_value = rewrite_map.get(value)
        if new_value is None:
            return match.group(0)
        return '%s%s%s%s' % (
            match.group('prefix'),
            match.group('quote'),
            new_value,
            match.group('quote'),
        )

    rewritten = _ATTRIBUTE.sub(replace, text)
    os.makedirs(naming.fs_path(os.path.dirname(destination)), exist_ok=True)
    with open(naming.fs_path(destination), 'w', encoding='UTF-8') as ofs:
        ofs.write(rewritten)
