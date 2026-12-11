"""Read authoritative course structure from the downloader crawl cache."""

import json
import logging
import os
import re
from dataclasses import dataclass, field

from . import naming

_CACHE_NAME = 'crawl.json'
_PREFIX = re.compile(r'^\s*(\d+)\s*@')


@dataclass
class ItemMeta:
    title: str
    slug: str
    type: str
    id: str = ''
    description: str = ''


@dataclass
class LessonMeta:
    title: str
    slug: str
    items: list[ItemMeta] = field(default_factory=list)


@dataclass
class ModuleMeta:
    title: str
    slug: str
    lessons: list[LessonMeta] = field(default_factory=list)
    description: str = ''
    id: str = ''


@dataclass
class CourseMeta:
    title: str
    slug: str
    course_id: str = ''
    modules: list[ModuleMeta] = field(default_factory=list)
    description: str = ''
    partner: str = ''
    logo_url: str = ''
    poster_url: str = ''

    def module(self, index):
        if index is None or index < 0 or index >= len(self.modules):
            return None
        return self.modules[index]

    def lesson(self, module_index, lesson_index):
        module = self.module(module_index)
        if module is None or lesson_index is None:
            return None
        if lesson_index < 0 or lesson_index >= len(module.lessons):
            return None
        return module.lessons[lesson_index]

    def item(self, module_index, lesson_index, item_index):
        lesson = self.lesson(module_index, lesson_index)
        if lesson is None or item_index is None:
            return None
        if item_index < 0 or item_index >= len(lesson.items):
            return None
        return lesson.items[item_index]


def index_from_name(name):
    """Return the zero-based index encoded as ``NN@`` in a downloader name."""

    match = _PREFIX.match(str(name or ''))
    if not match:
        return None
    return int(match.group(1)) - 1


def sort_key(name):
    """Natural, case-insensitive ordering for downloader names."""

    parts = re.split(r'(\d+)', str(name or '').casefold())
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts)


def _clean_title(value):
    return ' '.join(str(value or '').split())


def _parse_items(payload):
    items = []
    for raw in payload.get('items') or []:
        items.append(
            ItemMeta(
                title=_clean_title(raw.get('name')) or _clean_title(raw.get('slug')),
                slug=str(raw.get('slug') or ''),
                type=str(raw.get('type') or ''),
                id=str(raw.get('id') or ''),
                description=_clean_title(raw.get('description')),
            )
        )
    return items


def _parse_lessons(payload):
    lessons = []
    for raw in payload.get('lessons') or []:
        lessons.append(
            LessonMeta(
                title=_clean_title(raw.get('name')) or _clean_title(raw.get('slug')),
                slug=str(raw.get('slug') or ''),
                items=_parse_items(raw),
            )
        )
    return lessons


def _parse_modules(payload):
    modules = []
    for raw in payload.get('modules') or []:
        modules.append(
            ModuleMeta(
                title=_clean_title(raw.get('name')) or _clean_title(raw.get('slug')),
                slug=str(raw.get('slug') or ''),
                lessons=_parse_lessons(raw),
                description=_clean_title(raw.get('description')),
                id=str(raw.get('id') or ''),
            )
        )
    return modules


def _parse_course(payload):
    title = _clean_title(payload.get('name')) or _clean_title(payload.get('slug'))
    return CourseMeta(
        title=title or 'Coursera Course',
        slug=str(payload.get('slug') or ''),
        course_id=str(payload.get('id') or ''),
        modules=_parse_modules(payload),
        description=_clean_title(payload.get('description')),
        partner=_clean_title(payload.get('partner')),
        logo_url=str(payload.get('brandingImage') or payload.get('logo') or ''),
        poster_url=str(payload.get('promoPhoto') or ''),
    )


def load_courses(course_dir):
    """Return course metadata entries found in ``<course>/.cache/crawl.json``.

    A specialization payload yields one entry per contained course. Signed media
    URLs are deliberately ignored; only titles and structure are retained.
    """

    path = os.path.join(course_dir, '.cache', _CACHE_NAME)
    if not os.path.isfile(naming.fs_path(path)):
        return []

    try:
        with open(naming.fs_path(path), encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError) as exc:
        logging.warning('[media-export] cannot read %s: %s', path, exc)
        return []

    if isinstance(payload, list):
        return [_parse_course(item) for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []

    courses = payload.get('courses')
    if isinstance(courses, list) and courses:
        return [
            _parse_course(item) for item in courses if isinstance(item, dict)
        ]
    return [_parse_course(payload)]


def course_source_dirs(course_dir):
    """Expand a specialization directory into its contained course directories."""

    if not os.path.isdir(naming.fs_path(course_dir)):
        return []
    courses = load_courses(course_dir)
    if len(courses) <= 1:
        return [course_dir]

    try:
        children = [
            name
            for name in os.listdir(naming.fs_path(course_dir))
            if os.path.isdir(naming.fs_path(os.path.join(course_dir, name)))
        ]
    except OSError:
        return [course_dir]

    expanded = []
    for index, course in enumerate(courses):
        match = None
        for name in children:
            if index_from_name(name) == index:
                match = os.path.join(course_dir, name)
                break
        if match is None and course.slug:
            for name in children:
                if course.slug[:20].casefold() in name.casefold():
                    match = os.path.join(course_dir, name)
                    break
        if match is not None:
            expanded.append(match)
    return expanded or [course_dir]


def show_name(course_dir, courses):
    if courses and courses[0].title:
        return courses[0].title
    return naming.humanize_slug(os.path.basename(os.path.normpath(course_dir))) or (
        'Coursera Course'
    )
