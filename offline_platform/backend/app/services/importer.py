"""Import downloaded Coursera archives into the local library.

The crawler cache supplies real titles, identifiers and ordering. The filesystem supplies the
actual media, readings, subtitles and attachments. Nothing is renamed, moved or deleted, and
imports are idempotent: lessons are upserted so existing progress survives a rescan.
"""
from __future__ import annotations

import datetime as dt
import json
import mimetypes
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import config
from ..models import Course, Lesson, Module, Resource
from .manifest import (
    CourseManifest,
    ManifestCourse,
    ManifestLesson,
    ManifestModule,
    ManifestResource,
    write_manifest,
)

NUMBERED = re.compile(r'^(\d+)@(.+)$')
VIDEO_EXT = {'.mp4', '.mkv', '.webm', '.mov'}
AUDIO_EXT = {'.mp3', '.m4a', '.wav', '.aac', '.ogg'}
SUBTITLE_EXT = {'.srt', '.vtt'}
READING_EXT = {'.html', '.htm'}
ATTACHMENT_EXT = {
    '.pdf',
    '.zip',
    '.rar',
    '.7z',
    '.docx',
    '.doc',
    '.pptx',
    '.xlsx',
    '.csv',
    '.ipynb',
    '.py',
    '.txt',
    '.md',
    '.json',
}
ITEM_TYPE_MAP = {
    'Lecture': 'video',
    'Supplement': 'reading',
    'Quiz': 'quiz',
    'Assignment': 'quiz',
    'Lab': 'attachment',
}
MIME_OVERRIDES = {
    '.mp4': 'video/mp4',
    '.mkv': 'video/x-matroska',
    '.webm': 'video/webm',
    '.mp3': 'audio/mpeg',
    '.m4a': 'audio/mp4',
    '.wav': 'audio/wav',
    '.srt': 'application/x-subrip',
    '.vtt': 'text/vtt',
    '.html': 'text/html',
    '.pdf': 'application/pdf',
    '.ipynb': 'application/x-ipynb+json',
    '.md': 'text/markdown',
}


@dataclass
class ResourceData:
    kind: str
    path: str
    language: str = ''
    mime: str = ''
    position: int = 0


@dataclass
class LessonData:
    source_id: str
    stable_key: str
    title: str
    lesson_type: str
    position: int
    duration: float | None = None
    available: bool = True
    group_title: str = ''
    directory: Path | None = None
    resources: list[ResourceData] = field(default_factory=list)


@dataclass
class ModuleData:
    source_id: str
    title: str
    description: str
    position: int
    lessons: list[LessonData] = field(default_factory=list)


@dataclass
class CourseData:
    source_id: str
    slug: str
    title: str
    description: str
    source_url: str
    kind: str
    position: int
    local_dir: Path
    modules: list[ModuleData] = field(default_factory=list)
    collection_slug: str = ''
    collection_title: str = ''
    artwork_path: str | None = None


@dataclass
class ImportStats:
    courses: int = 0
    modules: int = 0
    lessons: int = 0
    resources: int = 0
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        with path.open(encoding='utf-8') as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def find_crawl(course_dir: Path) -> dict[str, Any] | None:
    for candidate in (course_dir / '.cache' / 'crawl.json', course_dir / 'crawl.json'):
        if candidate.is_file():
            payload = _load_json(candidate)
            if payload:
                return payload
    return None


def find_certificate(directory: Path) -> dict[str, Any] | None:
    candidate = directory / '.cache' / 'certificate.json'
    if candidate.is_file():
        return _load_json(candidate)
    return None


def numbered_entries(directory: Path) -> list[tuple[int, Path]]:
    entries: list[tuple[int, Path]] = []
    try:
        children = list(directory.iterdir())
    except OSError:
        return entries
    for child in children:
        if not child.is_dir() or child.name.startswith('.'):
            continue
        match = NUMBERED.match(child.name)
        if match:
            entries.append((int(match.group(1)), child))
    return sorted(entries, key=lambda item: (item[0], item[1].name))


def clean_title(value: str | None) -> str:
    return re.sub(r'\s+', ' ', (value or '')).strip()


def prettify_slug(name: str) -> str:
    match = NUMBERED.match(name)
    stem = match.group(2) if match else name
    stem = stem.replace('-', ' ').replace('_', ' ').strip()
    words = []
    for word in stem.split():
        words.append(word if word.isupper() else word[:1].upper() + word[1:])
    return ' '.join(words) or name


def _match_by_position(entries: list[tuple[int, Path]], items: list[dict]) -> list[tuple[Path, dict]]:
    """Pair numbered directories with crawl nodes, preferring the numeric prefix."""
    by_prefix = {prefix: path for prefix, path in entries}
    paired: list[tuple[Path, dict]] = []
    for index, item in enumerate(items or []):
        path = by_prefix.get(index + 1)
        if path is None and index < len(entries):
            path = entries[index][1]
        if path is not None:
            paired.append((path, item))
    return paired


def _mime(path: Path) -> str:
    extension = path.suffix.lower()
    if extension in MIME_OVERRIDES:
        return MIME_OVERRIDES[extension]
    guessed, _encoding = mimetypes.guess_type(path.name)
    return guessed or 'application/octet-stream'


def _subtitle_language(path: Path) -> str:
    parts = path.name.split('.')
    if len(parts) >= 3:
        candidate = parts[-2]
        if 2 <= len(candidate) <= 5 and candidate.isalpha():
            return candidate.lower()
    return ''


def _files(directory: Path) -> list[Path]:
    try:
        return sorted(
            (item for item in directory.iterdir() if item.is_file()),
            key=lambda item: item.name.lower(),
        )
    except OSError:
        return []


def _pick_primary(files: Iterable[Path], extensions: set[str]) -> Path | None:
    candidates = [item for item in files if item.suffix.lower() in extensions]
    return max(candidates, key=lambda item: item.stat().st_size) if candidates else None


def _build_resources(item_dir: Path | None) -> tuple[str, bool, list[ResourceData]]:
    if item_dir is None or not item_dir.is_dir():
        return '', False, []
    files = _files(item_dir)
    video = _pick_primary(files, VIDEO_EXT)
    audio = _pick_primary(files, AUDIO_EXT)
    reading = _pick_primary(files, READING_EXT)
    attachments = [item for item in files if item.suffix.lower() in ATTACHMENT_EXT]

    resources: list[ResourceData] = []
    if video is not None:
        lesson_type = 'video'
        resources.append(ResourceData('video', str(video), mime=_mime(video)))
        stem = video.stem
        subtitles = [item for item in files if item.suffix.lower() in SUBTITLE_EXT]
        subtitles.sort(key=lambda item: (item.stem != stem, item.name.lower()))
        for subtitle in subtitles:
            resources.append(
                ResourceData(
                    'subtitle',
                    str(subtitle),
                    language=_subtitle_language(subtitle),
                    mime=_mime(subtitle),
                )
            )
    elif reading is not None:
        lesson_type = 'reading'
        for html_file in files:
            if html_file.suffix.lower() in READING_EXT:
                resources.append(ResourceData('reading', str(html_file), mime=_mime(html_file)))
        for audio_file in files:
            if audio_file.suffix.lower() in AUDIO_EXT:
                resources.append(ResourceData('audio', str(audio_file), mime=_mime(audio_file)))
    elif audio is not None:
        lesson_type = 'audio'
        for audio_file in files:
            if audio_file.suffix.lower() in AUDIO_EXT:
                resources.append(ResourceData('audio', str(audio_file), mime=_mime(audio_file)))
    elif attachments:
        lesson_type = 'attachment'
    else:
        lesson_type = 'unavailable'

    for position, attachment in enumerate(attachments):
        resources.append(
            ResourceData('attachment', str(attachment), mime=_mime(attachment), position=position)
        )
    for position, resource in enumerate(resources):
        resource.position = position
    return lesson_type, bool([r for r in resources if r.kind != 'attachment'] or attachments), resources


def _index(value: Any, default: int = -1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _merge_lesson_items(
    crawl_items: list[dict],
    skipped_items: list[dict],
    item_entries: list[tuple[int, Path]],
) -> list[tuple[Path | None, dict, bool]]:
    """Interleave downloaded items with outline items the crawler had to skip.

    Downloaded directories are numbered by the order the crawler kept, so skipped entries are
    re-inserted at the online position recorded on them. The third tuple value marks an entry
    that has no local files because Coursera withheld it.
    """
    item_by_prefix = {prefix: path for prefix, path in item_entries}
    downloaded: list[tuple[Path | None, dict]] = []
    used: set[Path] = set()
    for order, node in enumerate(crawl_items):
        directory = item_by_prefix.get(order + 1)
        if directory is None and order < len(item_entries):
            directory = item_entries[order][1]
        if directory is not None:
            used.add(directory)
        downloaded.append((directory, node))

    total_guess = len(downloaded) + len(skipped_items)
    by_position: dict[int, dict] = {}
    leftovers: list[dict] = []
    for node in skipped_items:
        position = _index(node.get('position'))
        if 0 <= position < total_guess and position not in by_position:
            by_position[position] = node
        else:
            leftovers.append(node)

    merged: list[tuple[Path | None, dict, bool]] = []
    cursor = 0
    for position in range(len(downloaded) + len(by_position)):
        if position in by_position:
            merged.append((None, by_position[position], True))
        elif cursor < len(downloaded):
            directory, node = downloaded[cursor]
            cursor += 1
            merged.append((directory, node, False))
    merged.extend((None, node, True) for node in leftovers)
    for _prefix, directory in item_entries:
        if directory not in used:
            merged.append((directory, {}, False))
    return merged


def _outline_slots(
    nodes: list[dict],
    skipped_by_key: dict[str, list[dict]],
    *,
    key_field: str,
    index_field: str,
) -> dict[int, tuple[dict, list[dict]]]:
    """Place outline nodes at their online index, inserting withheld-only entries.

    ``skippedItems`` records Course objects that Coursera withheld (locked quizzes, peer
    reviews, whole modules or lessons) together with their online ``module_index`` and
    ``lesson_index``. Nodes downloaded by the crawler keep the online relative order but are
    not guaranteed to carry indexes, so a node with withheld children borrows their index and
    the remaining nodes fill the free slots in crawl order.
    """

    reserved: dict[int, str] = {}
    for key, children in skipped_by_key.items():
        indexes = [
            _index(child.get(index_field)) for child in children if _index(child.get(index_field)) >= 0
        ]
        if indexes:
            reserved.setdefault(min(indexes), key)

    slots: dict[int, tuple[dict, list[dict]]] = {}
    cursor = 0

    def free_slot() -> int:
        nonlocal cursor
        while cursor in slots or cursor in reserved:
            cursor += 1
        return cursor

    for node in nodes:
        key = str(node.get(key_field) or '')
        children = skipped_by_key.get(key, [])
        known = None
        if children:
            indexes = [
                _index(child.get(index_field))
                for child in children
                if _index(child.get(index_field)) >= 0
            ]
            if indexes:
                known = min(indexes)
        slot = known if known is not None else free_slot()
        slots[slot] = (node, children)
        if slot >= cursor:
            cursor = slot + 1

    for key, children in skipped_by_key.items():
        indexes = [
            _index(child.get(index_field)) for child in children if _index(child.get(index_field)) >= 0
        ]
        slot = min(indexes) if indexes else free_slot()
        if slot not in slots:
            slots[slot] = ({}, children)

    return slots


def _module_lessons(
    module_dir: Path | None,
    module_node: dict,
    *,
    skipped_items: list[dict] | None = None,
) -> list[LessonData]:
    lessons: list[LessonData] = []
    lesson_entries = numbered_entries(module_dir) if module_dir is not None else []
    lesson_by_prefix = {prefix: path for prefix, path in lesson_entries}
    crawl_lessons = [node for node in module_node.get('lessons') or [] if isinstance(node, dict)]

    skipped_by_lesson: dict[str, list[dict]] = {}
    for node in skipped_items or []:
        key = str(node.get('lesson_id') or node.get('lesson_slug') or '')
        if key:
            skipped_by_lesson.setdefault(key, []).append(node)

    slots = _outline_slots(
        crawl_lessons,
        skipped_by_lesson,
        key_field='id',
        index_field='lesson_index',
    )
    used: set[Path] = set()
    order = 0
    for slot in sorted(slots):
        lesson_node, skipped_for_lesson = slots[slot]
        lesson_dir = None
        if lesson_node:
            order += 1
            lesson_dir = lesson_by_prefix.get(order)
            if lesson_dir is None and order <= len(lesson_entries):
                lesson_dir = lesson_entries[order - 1][1]
            if lesson_dir is not None:
                used.add(lesson_dir)
        slots[slot] = (lesson_node, skipped_for_lesson, lesson_dir)
    for _prefix, lesson_dir in lesson_entries:
        if lesson_dir in used:
            continue
        slot = 0
        while slot in slots:
            slot += 1
        slots[slot] = ({}, [], lesson_dir)
        used.add(lesson_dir)

    for slot in sorted(slots):
        lesson_node, skipped_for_lesson, lesson_dir = slots[slot]
        lesson_title = (
            clean_title(lesson_node.get('name'))
            or clean_title((skipped_for_lesson[0] if skipped_for_lesson else {}).get('lesson_title'))
            or (prettify_slug(lesson_dir.name) if lesson_dir else 'Untitled lesson')
        )
        lesson_slug = str(
            lesson_node.get('slug')
            or (skipped_for_lesson[0].get('lesson_slug') if skipped_for_lesson else '')
            or (lesson_dir.name if lesson_dir else '')
        )
        group_title = clean_title(lesson_node.get('name')) or (
            clean_title(skipped_for_lesson[0].get('lesson_title')) if skipped_for_lesson else ''
        )
        items = [node for node in lesson_node.get('items') or [] if isinstance(node, dict)]
        item_entries = numbered_entries(lesson_dir) if lesson_dir is not None else []

        if not items and not skipped_for_lesson:
            direct_files = _files(lesson_dir) if lesson_dir is not None else []
            lesson_type, available, resources = _build_resources(
                lesson_dir if direct_files else None
            )
            lessons.append(
                LessonData(
                    source_id=str(lesson_node.get('id') or ''),
                    stable_key=lesson_slug,
                    title=lesson_title,
                    lesson_type=lesson_type or 'unavailable',
                    position=(slot + 1) * 1000,
                    available=available,
                    directory=lesson_dir,
                    resources=resources,
                )
            )
            continue

        merged = _merge_lesson_items(items, skipped_for_lesson, item_entries)
        for item_index, (item_dir, item_node, withheld) in enumerate(merged, start=1):
            title = clean_title(item_node.get('name') or item_node.get('title'))
            if not title:
                title = prettify_slug(item_dir.name) if item_dir else lesson_title
            declared = ITEM_TYPE_MAP.get(str(item_node.get('type') or ''), '')
            if item_dir is None:
                lesson_type = 'unavailable' if withheld else (declared or 'unavailable')
                available = False
                resources: list[ResourceData] = []
            else:
                lesson_type, available, resources = _build_resources(item_dir)
                if declared == 'quiz' and resources:
                    lesson_type = 'quiz'
                elif lesson_type == 'unavailable':
                    lesson_type = declared or 'attachment'
                    available = False
            identity = item_dir.name if item_dir else str(item_node.get('slug') or item_index)
            lessons.append(
                LessonData(
                    source_id=str(item_node.get('id') or ''),
                    stable_key='%s/%s' % (lesson_slug, identity),
                    title=title,
                    group_title=group_title,
                    lesson_type=lesson_type,
                    position=slot * 1000 + item_index,
                    available=available,
                    directory=item_dir,
                    resources=resources,
                )
            )
    return lessons


def _normalise(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', value.casefold())


def find_show_dir(media_root: Path | None, title: str) -> Path | None:
    if media_root is None or not media_root.is_dir():
        return None
    target = _normalise(title)
    if not target:
        return None
    try:
        candidates = [item for item in media_root.iterdir() if item.is_dir()]
    except OSError:
        return None
    for candidate in sorted(candidates, key=lambda item: item.name):
        name = _normalise(candidate.name)
        if name and (name in target or target in name):
            return candidate
    return None


def _first_image(directory: Path, names: Iterable[str]) -> Path | None:
    for name in names:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def find_artwork(
    media_root: Path | None,
    show_title: str,
    *,
    season: int | None = None,
) -> str | None:
    show = find_show_dir(media_root, show_title)
    if show is None:
        return None
    if season is not None:
        season_dir = show / ('Season %02d' % season)
        poster = _first_image(season_dir, ['poster.jpg', 'poster.png', 'poster.jpeg'])
        if poster is not None:
            return str(poster)
        if not (show / ('Season %02d' % season)).is_dir():
            return None
    poster = _first_image(show, ['poster.png', 'poster.jpg', 'poster.jpeg'])
    return str(poster) if poster is not None else None


def build_course_data(
    course_dir: Path,
    crawl: dict[str, Any],
    *,
    certificate_course: dict[str, Any] | None = None,
    certificate: dict[str, Any] | None = None,
    collection: dict[str, Any] | None = None,
    media_root: Path | None = None,
    position: int = 0,
) -> CourseData:
    title = clean_title(
        (certificate_course or {}).get('title') or crawl.get('name') or course_dir.name
    )
    slug = str((certificate_course or {}).get('slug') or crawl.get('slug') or course_dir.name)
    description = clean_title(
        (certificate_course or {}).get('description') or crawl.get('description') or ''
    )
    if certificate and certificate_course:
        source_url = str((certificate_course or {}).get('url') or '')
    else:
        source_url = str(crawl.get('url') or '')
    if not source_url:
        source_url = 'https://www.coursera.org/learn/%s' % slug
    kind = 'certificate' if certificate else 'course'
    group = certificate or collection or {}
    collection_title = clean_title(group.get('title') or '')
    collection_slug = str(group.get('slug') or '')

    show_title = collection_title if certificate else title
    artwork = find_artwork(
        media_root,
        show_title,
        season=position if certificate and position else None,
    )

    modules: list[ModuleData] = []
    module_dirs = numbered_entries(course_dir)
    module_by_prefix = {prefix: path for prefix, path in module_dirs}
    crawl_modules = [node for node in crawl.get('modules') or [] if isinstance(node, dict)]
    skipped_items = [
        node for node in crawl.get('skippedItems') or [] if isinstance(node, dict)
    ]

    skipped_by_module: dict[str, list[dict]] = {}
    for node in skipped_items:
        key = str(node.get('module_id') or node.get('module_slug') or '')
        if key:
            skipped_by_module.setdefault(key, []).append(node)

    slots = _outline_slots(
        crawl_modules,
        skipped_by_module,
        key_field='id',
        index_field='module_index',
    )
    used_dirs: set[Path] = set()
    order = 0
    for slot in sorted(slots):
        module_node, skipped_for_module = slots[slot]
        module_dir = None
        if module_node:
            order += 1
            module_dir = module_by_prefix.get(order)
            if module_dir is None and order <= len(module_dirs):
                module_dir = module_dirs[order - 1][1]
            if module_dir is not None:
                used_dirs.add(module_dir)
        slots[slot] = (module_node, skipped_for_module, module_dir)
    for _prefix, module_dir in module_dirs:
        if module_dir in used_dirs:
            continue
        slot = 0
        while slot in slots:
            slot += 1
        slots[slot] = ({}, [], module_dir)
        used_dirs.add(module_dir)

    for module_position, slot in enumerate(sorted(slots), start=1):
        module_node, skipped_for_module, module_dir = slots[slot]
        withheld = skipped_for_module[0] if skipped_for_module else {}
        modules.append(
            ModuleData(
                source_id=str(module_node.get('id') or withheld.get('module_id') or ''),
                title=clean_title(module_node.get('name'))
                or clean_title(withheld.get('module_title'))
                or (prettify_slug(module_dir.name) if module_dir else 'Untitled module'),
                description=clean_title(module_node.get('description')),
                position=module_position,
                lessons=_module_lessons(
                    module_dir,
                    module_node,
                    skipped_items=skipped_for_module,
                ),
            )
        )

    return CourseData(
        source_id=str((certificate_course or {}).get('id') or crawl.get('id') or ''),
        slug=slug,
        title=title,
        description=description,
        source_url=source_url,
        kind=kind,
        position=position,
        local_dir=course_dir,
        modules=modules,
        collection_slug=collection_slug,
        collection_title=collection_title,
        artwork_path=artwork,
    )


def _relative(course_dir: Path, path: str) -> str:
    try:
        return Path(os.path.relpath(path, course_dir)).as_posix()
    except ValueError:
        return ''


def build_manifest(data: CourseData) -> CourseManifest:
    modules: list[ManifestModule] = []
    for module in data.modules:
        lessons = []
        for lesson in module.lessons:
            resources = []
            for resource in lesson.resources:
                relative = _relative(data.local_dir, resource.path)
                if not relative:
                    continue
                resources.append(
                    ManifestResource(
                        kind=resource.kind,
                        path=relative,
                        language=resource.language,
                        mime=resource.mime,
                    )
                )
            lessons.append(
                ManifestLesson(
                    id=lesson.source_id or lesson.stable_key,
                    stable_key=lesson.stable_key,
                    title=lesson.title,
                    type=lesson.lesson_type,
                    order=lesson.position,
                    duration=lesson.duration,
                    available=lesson.available,
                    resources=resources,
                )
            )
        modules.append(
            ManifestModule(
                id=module.source_id or str(module.position),
                title=module.title,
                description=module.description,
                order=module.position,
                lessons=lessons,
            )
        )
    artwork = data.artwork_path
    if artwork:
        relative = _relative(data.local_dir, artwork)
        artwork = relative or None
    return CourseManifest(
        generated_at=dt.datetime.now(dt.timezone.utc),
        course=ManifestCourse(
            id=data.source_id,
            slug=data.slug,
            title=data.title,
            description=data.description,
            source_url=data.source_url,
            kind=data.kind,
            collection_slug=data.collection_slug,
            collection_title=data.collection_title,
            artwork=artwork,
        ),
        modules=modules,
    )


def manifest_path(course_id: int) -> Path:
    return config.DATA_DIR / 'manifests' / ('%s.json' % course_id)


def import_course_data(session: Session, data: CourseData, stats: ImportStats) -> Course:
    course = session.scalar(select(Course).where(Course.local_dir == str(data.local_dir)))
    if course is None:
        course = Course(local_dir=str(data.local_dir))
        session.add(course)
        session.flush()
    course.source_id = data.source_id
    course.slug = data.slug
    course.title = data.title
    course.description = data.description
    course.source_url = data.source_url
    course.kind = data.kind
    course.position = data.position
    course.collection_slug = data.collection_slug
    course.collection_title = data.collection_title
    course.artwork_path = data.artwork_path
    course.updated_at = dt.datetime.now(dt.timezone.utc)
    stats.courses += 1

    existing_modules = {
        module.position: module for module in session.scalars(
            select(Module).where(Module.course_id == course.id)
        )
    }
    for module_data in data.modules:
        module = existing_modules.get(module_data.position)
        if module is None:
            module = Module(course_id=course.id, position=module_data.position)
            session.add(module)
            session.flush()
        module.source_id = module_data.source_id
        module.title = module_data.title
        module.description = module_data.description
        stats.modules += 1

        existing_lessons = list(
            session.scalars(select(Lesson).where(Lesson.module_id == module.id))
        )
        by_key = {
            lesson.stable_key: lesson for lesson in existing_lessons if lesson.stable_key
        }
        by_position = {lesson.position: lesson for lesson in existing_lessons}
        # Free every position first so inserted outline items cannot collide with a swap.
        offset = (
            max(
                max((lesson.position for lesson in existing_lessons), default=0),
                max((item.position for item in module_data.lessons), default=0),
            )
            + 1
        )
        for lesson in existing_lessons:
            lesson.position += offset
        # Flush the offset first: assignments below may swap positions between rows.
        session.flush()
        matched: set[int] = set()
        for lesson_data in module_data.lessons:
            lesson = by_key.get(lesson_data.stable_key)
            if lesson is None or id(lesson) in matched:
                lesson = by_position.get(lesson_data.position)
            if lesson is not None and id(lesson) in matched:
                lesson = None
            if lesson is None:
                lesson = Lesson(module_id=module.id, position=lesson_data.position)
                session.add(lesson)
                session.flush()
            else:
                matched.add(id(lesson))
            lesson.source_id = lesson_data.source_id
            lesson.stable_key = lesson_data.stable_key
            lesson.title = lesson_data.title
            lesson.group_title = lesson_data.group_title
            lesson.lesson_type = lesson_data.lesson_type
            lesson.duration = lesson_data.duration
            lesson.available = lesson_data.available
            lesson.position = lesson_data.position
            stats.lessons += 1

            session.execute(delete(Resource).where(Resource.lesson_id == lesson.id))
            for resource_data in lesson_data.resources:
                session.add(
                    Resource(
                        lesson_id=lesson.id,
                        kind=resource_data.kind,
                        path=resource_data.path,
                        language=resource_data.language,
                        mime=resource_data.mime,
                        available=Path(resource_data.path).is_file(),
                        position=resource_data.position,
                    )
                )
                stats.resources += 1

        for lesson in existing_lessons:
            if id(lesson) in matched:
                continue
            # The lesson is no longer part of the Coursera outline; keeping it at a free
            # position would surface content the course has removed.
            session.delete(lesson)

    wanted_modules = {module_data.position for module_data in data.modules}
    for position, module in existing_modules.items():
        if position not in wanted_modules:
            session.delete(module)
    session.commit()

    manifest = build_manifest(data)
    target = manifest_path(course.id)
    try:
        write_manifest(manifest, target)
    except OSError as exc:
        stats.errors.append('manifest for %s: %s' % (data.title, exc))
    return course


def _spec_children(spec_dir: Path, crawl: dict[str, Any]) -> list[tuple[Path, dict]]:
    entries = numbered_entries(spec_dir)
    crawl_courses = [node for node in crawl.get('courses') or [] if isinstance(node, dict)]
    return _match_by_position(entries, crawl_courses)


def discover_library(
    library_root: Path,
    media_root: Path | None = None,
    max_depth: int = 2,
) -> tuple[list[CourseData], ImportStats]:
    """Find every importable course under a library root without descending into courses."""
    stats = ImportStats()
    courses: list[CourseData] = []

    def add_spec(spec_dir: Path, crawl: dict[str, Any]) -> None:
        certificate = find_certificate(spec_dir)
        spec_children = _spec_children(spec_dir, crawl)
        if not spec_children:
            stats.skipped.append('%s (no downloaded courses)' % spec_dir)
        for index, (course_dir, course_node) in enumerate(spec_children, start=1):
            child_crawl = find_crawl(course_dir) or {
                'type': 'Course',
                'id': course_node.get('id'),
                'name': course_node.get('name'),
                'slug': course_node.get('slug'),
                'description': course_node.get('description') or '',
                'modules': course_node.get('modules') or [],
                'skippedItems': course_node.get('skippedItems') or [],
            }
            certificate_course = None
            if certificate:
                certificate_course = next(
                    (
                        item
                        for item in certificate.get('courses') or []
                        if str(item.get('slug')) == str(course_node.get('slug'))
                        or str(item.get('id')) == str(course_node.get('id'))
                    ),
                    None,
                )
                if (
                    certificate_course is None
                    and index <= len(certificate.get('courses') or [])
                ):
                    certificate_course = certificate['courses'][index - 1]
            courses.append(
                build_course_data(
                    course_dir,
                    child_crawl,
                    certificate_course=certificate_course,
                    certificate=certificate,
                    collection={'title': crawl.get('name'), 'slug': crawl.get('slug')},
                    media_root=media_root,
                    position=index,
                )
            )

    def handle(directory: Path, crawl: dict[str, Any]) -> None:
        if str(crawl.get('type') or '') == 'Spec':
            add_spec(directory, crawl)
        else:
            courses.append(build_course_data(directory, crawl, media_root=media_root))

    def scan(directory: Path, depth: int) -> None:
        try:
            children = sorted(
                (
                    item
                    for item in directory.iterdir()
                    if item.is_dir() and not item.name.startswith('.')
                ),
                key=lambda item: item.name.lower(),
            )
        except OSError as exc:
            stats.errors.append('%s: %s' % (directory, exc))
            return
        for child in children:
            crawl = find_crawl(child)
            if crawl:
                handle(child, crawl)
                continue
            if depth < max_depth:
                scan(child, depth + 1)

    root_crawl = find_crawl(library_root)
    if root_crawl:
        handle(library_root, root_crawl)
    else:
        scan(library_root, 0)
    return courses, stats


def import_library(
    session: Session,
    library_root: Path,
    *,
    media_root: Path | None = None,
) -> ImportStats:
    stats = ImportStats()
    if not library_root.is_dir():
        stats.errors.append('library root not found: %s' % library_root)
        return stats
    courses, discover_stats = discover_library(library_root, media_root)
    stats.skipped.extend(discover_stats.skipped)
    stats.errors.extend(discover_stats.errors)
    for data in courses:
        if media_root is not None:
            data.artwork_path = find_artwork(
                media_root,
                data.collection_title if data.kind == 'certificate' else data.title,
                season=data.position if data.kind == 'certificate' else None,
            )
        import_course_data(session, data, stats)
    return stats
