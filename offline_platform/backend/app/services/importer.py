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


def _module_lessons(module_dir: Path, module_node: dict) -> list[LessonData]:
    lessons: list[LessonData] = []
    lesson_entries = numbered_entries(module_dir)
    lesson_by_prefix = {prefix: path for prefix, path in lesson_entries}
    crawl_lessons = [node for node in module_node.get('lessons') or [] if isinstance(node, dict)]

    sources: list[tuple[int, Path | None, dict]] = []
    if crawl_lessons:
        used: set[Path] = set()
        for index, node in enumerate(crawl_lessons, start=1):
            directory = lesson_by_prefix.get(index)
            if directory is None and index <= len(lesson_entries):
                directory = lesson_entries[index - 1][1]
            if directory is not None:
                used.add(directory)
            sources.append((index, directory, node))
        for prefix, directory in lesson_entries:
            if directory not in used:
                sources.append((prefix, directory, {}))
        sources.sort(key=lambda item: (item[0], item[1].name if item[1] else ''))
    else:
        sources = [(prefix, directory, {}) for prefix, directory in lesson_entries]

    for lesson_index, (_prefix, lesson_dir, lesson_node) in enumerate(sources, start=1):
        lesson_title = clean_title(lesson_node.get('name')) or (
            prettify_slug(lesson_dir.name) if lesson_dir else 'Untitled lesson'
        )
        lesson_slug = str(lesson_node.get('slug') or (lesson_dir.name if lesson_dir else ''))
        if lesson_dir is None:
            lessons.append(
                LessonData(
                    source_id=str(lesson_node.get('id') or ''),
                    stable_key=lesson_slug,
                    title=lesson_title,
                    lesson_type=ITEM_TYPE_MAP.get(str(lesson_node.get('type') or ''), 'unavailable'),
                    position=lesson_index * 1000,
                    available=False,
                )
            )
            continue

        items = [node for node in lesson_node.get('items') or [] if isinstance(node, dict)]
        item_entries = numbered_entries(lesson_dir)
        item_by_prefix = {prefix: path for prefix, path in item_entries}
        item_sources: list[tuple[int, Path | None, dict]] = []
        if items:
            used_items: set[Path] = set()
            for index, node in enumerate(items, start=1):
                directory = item_by_prefix.get(index)
                if directory is None and index <= len(item_entries):
                    directory = item_entries[index - 1][1]
                if directory is not None:
                    used_items.add(directory)
                item_sources.append((index, directory, node))
            for prefix, directory in item_entries:
                if directory not in used_items:
                    item_sources.append((prefix, directory, {}))
            item_sources.sort(key=lambda item: (item[0], item[1].name if item[1] else ''))
        elif item_entries:
            item_sources = [(prefix, directory, {}) for prefix, directory in item_entries]
        else:
            direct_files = _files(lesson_dir)
            lesson_type, available, resources = _build_resources(lesson_dir if direct_files else None)
            lessons.append(
                LessonData(
                    source_id=str(lesson_node.get('id') or ''),
                    stable_key=lesson_slug,
                    title=lesson_title,
                    lesson_type=lesson_type or 'unavailable',
                    position=lesson_index * 1000,
                    available=available,
                    directory=lesson_dir,
                    resources=resources,
                )
            )
            continue

        if not item_sources:
            lesson_type, available, resources = _build_resources(lesson_dir)
            lessons.append(
                LessonData(
                    source_id=str(lesson_node.get('id') or ''),
                    stable_key=lesson_slug,
                    title=lesson_title,
                    lesson_type=lesson_type or 'unavailable',
                    position=lesson_index * 1000,
                    available=available,
                    directory=lesson_dir,
                    resources=resources,
                )
            )
            continue

        for item_index, (item_prefix, item_dir, item_node) in enumerate(item_sources, start=1):
            title = clean_title(item_node.get('name'))
            if not title:
                title = prettify_slug(item_dir.name) if item_dir else lesson_title
            if item_dir is None:
                lesson_type = ITEM_TYPE_MAP.get(str(item_node.get('type') or ''), 'unavailable')
                available = False
                resources: list[ResourceData] = []
            else:
                lesson_type, available, resources = _build_resources(item_dir)
                if lesson_type == 'unavailable':
                    lesson_type = ITEM_TYPE_MAP.get(
                        str(item_node.get('type') or ''), 'attachment'
                    )
                    available = False
            lessons.append(
                LessonData(
                    source_id=str(item_node.get('id') or ''),
                    stable_key='%s/%s' % (
                        lesson_slug,
                        item_dir.name if item_dir else str(item_prefix),
                    ),
                    title=title,
                    lesson_type=lesson_type,
                    position=(lesson_index - 1) * 1000 + item_index,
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
    crawl_modules = [node for node in crawl.get('modules') or [] if isinstance(node, dict)]
    for module_position, (module_dir, module_node) in enumerate(
        _match_by_position(module_dirs, crawl_modules), start=1
    ):
        modules.append(
            ModuleData(
                source_id=str(module_node.get('id') or ''),
                title=clean_title(module_node.get('name')) or prettify_slug(module_dir.name),
                description=clean_title(module_node.get('description')),
                position=module_position,
                lessons=_module_lessons(module_dir, module_node),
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

        existing_lessons = {
            lesson.position: lesson for lesson in session.scalars(
                select(Lesson).where(Lesson.module_id == module.id)
            )
        }
        for lesson_data in module_data.lessons:
            lesson = existing_lessons.get(lesson_data.position)
            if lesson is None:
                lesson = Lesson(module_id=module.id, position=lesson_data.position)
                session.add(lesson)
                session.flush()
            lesson.source_id = lesson_data.source_id
            lesson.stable_key = lesson_data.stable_key
            lesson.title = lesson_data.title
            lesson.lesson_type = lesson_data.lesson_type
            lesson.duration = lesson_data.duration
            lesson.available = lesson_data.available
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
                'modules': course_node.get('modules') or [],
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
