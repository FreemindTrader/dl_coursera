"""Course completeness inventory, local coverage audit and report."""

import json
import os
import re
from dataclasses import dataclass, field
from urllib.parse import unquote

import bs4
import requests

from .Crawler import Crawler, login
from .define import URL_COURSE_1, URL_COURSE_2
from .markup import sanitize_asset_name

SUPPORTED_TYPES = {
    'lecture',
    'supplement',
    'staffGraded',
    'ungradedAssignment',
    'quiz',
    'assessOpenSinglePage',
}
QUIZ_TYPES = {'staffGraded', 'ungradedAssignment', 'quiz', 'assessOpenSinglePage'}
EXTERNAL_TYPES = {
    'ungradedLti': 'external LTI lab; Coursera exposes no downloadable payload',
    'coach': 'coach/pre-lab readiness item type is not handled by the downloader',
    'exam': 'exam items are intentionally not downloaded',
    'phasedPeer': 'peer review items are intentionally not downloaded',
    'discussionPrompt': 'discussion prompts are intentionally not downloaded',
    'gradedProgramming': 'graded programming items are intentionally not downloaded',
    'programming': 'programming items are intentionally not downloaded',
    'notebook': 'notebook items are intentionally not downloaded',
    'ungradedLab': 'ungraded lab items are intentionally not downloaded',
}
STATUS_VALUES = (
    'COMPLETE',
    'PARTIAL',
    'MISSING',
    'UNSUPPORTED',
    'ACCESS-RESTRICTED',
    'NOT-APPLICABLE',
)

_SCHEME = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//|#)', re.IGNORECASE)
_PREFIX = re.compile(r'^\s*\d+\s*@\s*')
_ASSET_ATTRIBUTES = {
    'audio': ('src',),
    'embed': ('src',),
    'iframe': ('src',),
    'img': ('src',),
    'input': ('src',),
    'link': ('href',),
    'object': ('data',),
    'script': ('src',),
    'source': ('src',),
    'track': ('src',),
    'video': ('src', 'poster'),
}


@dataclass
class InventoryItem:
    id: str
    type: str
    title: str
    slug: str
    module_id: str
    module_slug: str
    module_title: str
    module_index: int
    lesson_id: str
    lesson_slug: str
    lesson_title: str
    lesson_index: int
    position: int
    locked: bool = False


@dataclass
class Inventory:
    course_id: str
    slug: str
    title: str
    items: list = field(default_factory=list)
    source: str = 'live'
    note: str = ''

    def modules(self):
        modules = {}
        for item in self.items:
            key = (item.module_index, item.module_id, item.module_title)
            modules.setdefault(
                key,
                {
                    'index': item.module_index,
                    'id': item.module_id,
                    'title': item.module_title,
                    'lessons': {},
                },
            )
            lessons = modules[key]['lessons']
            lesson_key = (item.lesson_index, item.lesson_id, item.lesson_title)
            lessons.setdefault(
                lesson_key,
                {
                    'index': item.lesson_index,
                    'id': item.lesson_id,
                    'title': item.lesson_title,
                    'items': [],
                },
            )
            lessons[lesson_key]['items'].append(item)
        return list(modules.values())


def _clean(value):
    return ' '.join(str(value or '').split())


def fetch_inventory(cookies_file, slug):
    """Fetch the complete accessible outline, including unsupported item types."""

    with requests.Session() as sess:
        login(sess, cookies_file=cookies_file)
        first = Crawler._get(sess, URL_COURSE_1(slug))
        if 'elements' not in first:
            raise ValueError('course does not exist or is not accessible: %s' % slug)
        course = first['elements'][0]
        data = Crawler._get(sess, URL_COURSE_2(slug))['linked']

    items_by_id = {
        raw['id']: raw for raw in data.get('onDemandCourseMaterialItems.v2') or []
    }
    lessons_by_id = {
        raw['id']: raw for raw in data.get('onDemandCourseMaterialLessons.v1') or []
    }
    inventory = Inventory(
        course_id=str(course.get('id') or ''),
        slug=str(course.get('slug') or slug),
        title=_clean(course.get('name')) or slug,
        source='live',
    )
    for module_index, module in enumerate(
        data.get('onDemandCourseMaterialModules.v1') or []
    ):
        module_title = _clean(module.get('name'))
        for lesson_index, lesson_id in enumerate(module.get('lessonIds') or []):
            lesson = lessons_by_id.get(lesson_id)
            if not lesson:
                continue
            lesson_title = _clean(lesson.get('name'))
            for position, item_id in enumerate(lesson.get('itemIds') or []):
                raw = items_by_id.get(item_id)
                if not raw:
                    continue
                summary = raw.get('contentSummary') or {}
                inventory.items.append(
                    InventoryItem(
                        id=str(raw.get('id') or item_id),
                        type=str(summary.get('typeName') or 'unknown'),
                        title=_clean(raw.get('name')),
                        slug=str(raw.get('slug') or ''),
                        module_id=str(module.get('id') or ''),
                        module_slug=str(module.get('slug') or ''),
                        module_title=module_title,
                        module_index=module_index,
                        lesson_id=str(lesson.get('id') or lesson_id),
                        lesson_slug=str(lesson.get('slug') or ''),
                        lesson_title=lesson_title,
                        lesson_index=lesson_index,
                        position=position,
                        locked=bool(raw.get('isLocked')),
                    )
                )
    return inventory


def cached_inventory(course_dir):
    """Build a limited inventory from the downloader cache (offline mode)."""

    path = os.path.join(course_dir, '.cache', 'crawl.json')
    if not os.path.isfile(path):
        return Inventory(
            course_id='',
            slug=os.path.basename(os.path.normpath(course_dir)),
            title=os.path.basename(os.path.normpath(course_dir)),
            source='cache',
            note='no .cache/crawl.json; inventory is empty',
        )
    try:
        with open(path, encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError) as exc:
        return Inventory(
            course_id='',
            slug=os.path.basename(os.path.normpath(course_dir)),
            title=os.path.basename(os.path.normpath(course_dir)),
            source='cache',
            note='cannot read crawl.json: %s' % exc,
        )
    return inventory_from_payload(
        payload, fallback_title=os.path.basename(os.path.normpath(course_dir))
    )


def inventory_from_payload(payload, *, fallback_title=''):
    """Build a cached inventory from one course payload (crawl or spec child)."""

    if not isinstance(payload, dict):
        payload = {}
    inventory = Inventory(
        course_id=str(payload.get('id') or ''),
        slug=str(payload.get('slug') or ''),
        title=_clean(payload.get('name')) or fallback_title,
        source='cache',
        note='cached metadata including items skipped by the crawler',
    )
    for module_index, module in enumerate(payload.get('modules') or []):
        for lesson_index, lesson in enumerate(module.get('lessons') or []):
            for position, item in enumerate(lesson.get('items') or []):
                item_type = str(item.get('type') or '')
                type_name = {
                    'Lecture': 'lecture',
                    'Supplement': 'supplement',
                    'Quiz': str(item.get('contentType') or 'staffGraded'),
                }.get(item_type, item_type.lower() or 'unknown')
                inventory.items.append(
                    InventoryItem(
                        id=str(item.get('id') or ''),
                        type=type_name,
                        title=_clean(item.get('name')),
                        slug=str(item.get('slug') or ''),
                        module_id=str(module.get('id') or ''),
                        module_slug=str(module.get('slug') or ''),
                        module_title=_clean(module.get('name')),
                        module_index=module_index,
                        lesson_id=str(lesson.get('id') or ''),
                        lesson_slug=str(lesson.get('slug') or ''),
                        lesson_title=_clean(lesson.get('name')),
                        lesson_index=lesson_index,
                        position=position,
                    )
                )
    for raw in payload.get('skippedItems') or []:
        inventory.items.append(
            InventoryItem(
                id=str(raw.get('id') or ''),
                type=str(raw.get('type') or 'unknown'),
                title=_clean(raw.get('title')),
                slug=str(raw.get('slug') or ''),
                module_id=str(raw.get('module_id') or ''),
                module_slug=str(raw.get('module_slug') or ''),
                module_title=_clean(raw.get('module_title')),
                module_index=int(raw.get('module_index') or 0),
                lesson_id=str(raw.get('lesson_id') or ''),
                lesson_slug=str(raw.get('lesson_slug') or ''),
                lesson_title=_clean(raw.get('lesson_title')),
                lesson_index=int(raw.get('lesson_index') or 0),
                position=int(raw.get('position') or 0),
                locked=bool(raw.get('locked')),
            )
        )
    inventory.items.sort(
        key=lambda item: (item.module_index, item.lesson_index, item.position)
    )
    return inventory


def cached_assets(course_dir):
    """Map cached item ids to their advertised asset names and CML html."""

    path = os.path.join(course_dir, '.cache', 'crawl.json')
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError):
        return {}
    return assets_from_payload(payload)


def assets_from_payload(payload):
    """Map item ids to advertised asset names and CML html for one course."""

    assets = {}

    def walk(node):
        if isinstance(node, dict):
            node_type = str(node.get('type') or '')
            if node_type in {'Supplement', 'Quiz', 'Lecture'}:
                names = []
                html = ''
                for sub in node.get('items') or []:
                    for asset in sub.get('assets') or []:
                        name = asset.get('name')
                        if name:
                            names.append(name)
                    if not html and sub.get('html'):
                        html = sub['html']
                for asset in node.get('assets') or []:
                    name = asset.get('name')
                    if name:
                        names.append(name)
                assets[str(node.get('id') or '')] = {
                    'assets': names,
                    'html': html,
                }
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    return assets


def _slug_prefix(slug):
    return str(slug or '')[:40]


def _children(directory):
    try:
        return sorted(
            os.listdir(directory),
            key=lambda name: (len(name), name.casefold()),
        )
    except OSError:
        return []


def _find_dir(parent, slug, index=None):
    prefix = _slug_prefix(slug)
    candidates = []
    if index is not None:
        candidates.append('%02d@%s' % (index + 1, prefix))
    if prefix:
        candidates.extend(
            name for name in _children(parent) if name.endswith('@' + prefix)
        )
    for name in candidates:
        path = os.path.join(parent, name)
        if os.path.isdir(path):
            return path
    if prefix:
        for name in _children(parent):
            stripped = _PREFIX.sub('', name)
            if stripped and (
                stripped.casefold() == prefix.casefold()
                or stripped.casefold().startswith(prefix.casefold()[:24])
            ):
                path = os.path.join(parent, name)
                if os.path.isdir(path):
                    return path
    return None


def _find_item_dir(lesson_dir, item, claimed=None):
    """Find the downloaded directory for one inventory item.

    Coursera sometimes repeats an item slug inside the same lesson (for example a reading
    supplement and a lecture both named ``evaluation-metrics``). Directories are numbered in
    download order, so every match after the first must be consumed by the next item with the
    same slug instead of resolving to the same directory twice.
    """

    if not lesson_dir:
        return None
    prefix = _slug_prefix(item.slug)
    exact = []
    relaxed = []
    for name in _children(lesson_dir):
        path = os.path.join(lesson_dir, name)
        if not os.path.isdir(path):
            continue
        stripped = _PREFIX.sub('', name).casefold()
        if stripped == prefix.casefold():
            exact.append(path)
        elif prefix and stripped.startswith(prefix.casefold()[:24]):
            relaxed.append(path)
    for path in exact + relaxed:
        if claimed is not None:
            if path in claimed:
                continue
            claimed.add(path)
        return path
    return None


def _relative(path, root):
    return os.path.relpath(path, root).replace(os.sep, '/')


def _content_stats(html_path):
    try:
        with open(html_path, encoding='UTF-8', errors='replace') as ifs:
            text = ifs.read()
    except OSError:
        return {
            'text_chars': 0,
            'images': 0,
            'tables': 0,
            'lists': 0,
            'code_blocks': 0,
            'local_refs': 0,
            'missing_refs': [],
        }

    soup = bs4.BeautifulSoup(text, 'html.parser')
    stats = {
        'text_chars': len(soup.get_text(' ', strip=True)),
        'images': len(soup.find_all('img')),
        'tables': len(soup.find_all('table')),
        'lists': len(soup.find_all(['ul', 'ol'])),
        'code_blocks': len(soup.find_all(['pre', 'code'])),
        'local_refs': 0,
        'missing_refs': [],
    }
    source_dir = os.path.dirname(html_path)
    for tag in soup.find_all(True):
        attributes = _ASSET_ATTRIBUTES.get(tag.name.lower())
        if not attributes:
            continue
        for attribute in attributes:
            value = str(tag.get(attribute) or '').strip()
            if not value or _SCHEME.match(value) or value.startswith('/'):
                continue
            cleaned = unquote(value).split('#', 1)[0].split('?', 1)[0]
            if not cleaned:
                continue
            resolved = os.path.normpath(os.path.join(source_dir, cleaned))
            stats['local_refs'] += 1
            if not os.path.exists(resolved):
                stats['missing_refs'].append(value)
    return stats


def _file_names(directory):
    try:
        return os.listdir(directory)
    except OSError:
        return []


def _filename_map(directory):
    """Read the downloader's original-name -> stored-name map for one directory."""

    path = os.path.join(directory, '.filename-map.json')
    try:
        with open(path, encoding='utf-8') as ifs:
            data = json.load(ifs)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(old): str(new)
        for old, new in data.items()
        if isinstance(old, str) and isinstance(new, str) and new
    }


def _asset_candidates(name):
    raw = str(name or '')
    candidates = {sanitize_asset_name(raw)}
    decoded = unquote(raw)
    if decoded != raw:
        candidates.add(sanitize_asset_name(decoded))
    return candidates


def _has_asset(directory, name):
    entries = {entry.casefold(): entry for entry in _file_names(directory)}
    candidates = {candidate.casefold() for candidate in _asset_candidates(name)}
    if candidates.intersection(entries):
        return True
    # Names longer than Windows' per-component limit are stored under a shortened
    # filename; the downloader records that substitution beside the asset files.
    for old, new in _filename_map(directory).items():
        mapped = {candidate.casefold() for candidate in _asset_candidates(old)}
        if candidates.intersection(mapped) and new.casefold() in entries:
            return True
    for expected in candidates:
        stem, extension = os.path.splitext(expected)
        for folded in entries:
            if folded.startswith(stem + ' (') and folded.endswith(extension):
                return True
    return False


def _missing_cached_assets(item_dir, cached):
    if not item_dir or not cached:
        return []
    return [
        name for name in cached.get('assets') or [] if not _has_asset(item_dir, name)
    ]


def _expected_html(item_dir, item):
    if not item_dir:
        return None
    preferred = '01@%s.html' % _slug_prefix(item.slug)
    path = os.path.join(item_dir, preferred)
    if os.path.isfile(path):
        return path
    html_files = [
        name for name in _file_names(item_dir) if name.lower().endswith('.html')
    ]
    if html_files:
        return os.path.join(item_dir, sorted(html_files, key=len)[0])
    return None


def _check_html_item(item, item_dir, cached, course_dir):
    html_path = _expected_html(item_dir, item)
    if html_path is None:
        return {
            'status': 'MISSING' if item_dir is None else 'PARTIAL',
            'reason': 'item directory not found'
            if item_dir is None
            else 'HTML output is missing',
            'expected_output': '01@%s.html' % _slug_prefix(item.slug),
            'actual_output': [],
            'missing_assets': [],
            'content': {},
        }

    stats = _content_stats(html_path)
    missing_assets = list(stats.pop('missing_refs'))
    missing_assets.extend(
        name
        for name in _missing_cached_assets(item_dir, cached)
        if name not in missing_assets
    )
    meaningful = (
        stats['text_chars'] > 0
        or stats['images'] > 0
        or stats['tables'] > 0
        or stats['lists'] > 0
        or stats['code_blocks'] > 0
    )
    if not meaningful:
        status = 'PARTIAL'
        reason = 'HTML contains no meaningful text, images, tables, lists or code'
    elif missing_assets:
        status = 'PARTIAL'
        reason = 'missing local asset references'
    else:
        status = 'COMPLETE'
        reason = ''
    return {
        'status': status,
        'reason': reason,
        'expected_output': _relative(html_path, course_dir),
        'actual_output': [
            _relative(os.path.join(item_dir, name), course_dir)
            for name in sorted(_file_names(item_dir))
        ],
        'missing_assets': missing_assets,
        'content': stats,
    }


def _check_lecture(item, item_dir, cached, course_dir):
    if item_dir is None:
        return {
            'status': 'MISSING',
            'reason': 'item directory not found',
            'expected_output': '01@.mp4',
            'actual_output': [],
            'missing_assets': [],
            'content': {},
        }
    media = [
        name
        for name in _file_names(item_dir)
        if os.path.splitext(name)[1].lower()
        in {'.mp4', '.mkv', '.webm', '.m4v', '.mov', '.avi'}
    ]
    missing_assets = _missing_cached_assets(item_dir, cached)
    if not media:
        status = 'PARTIAL'
        reason = 'video file is missing'
    elif missing_assets:
        status = 'PARTIAL'
        reason = 'missing lecture asset(s)'
    else:
        status = 'COMPLETE'
        reason = ''
    return {
        'status': status,
        'reason': reason,
        'expected_output': '01@.mp4',
        'actual_output': [
            _relative(os.path.join(item_dir, name), course_dir)
            for name in sorted(_file_names(item_dir))
        ],
        'missing_assets': missing_assets,
        'content': {'media_files': sorted(media)},
    }


def verify_course(course_dir, inventory, *, cached=None):
    """Compare an inventory against files on disk and classify every item."""

    course_dir = os.path.abspath(course_dir)
    if cached is None:
        cached = cached_assets(course_dir)
    entries = []
    claimed_item_dirs: set[str] = set()
    for item in inventory.items:
        module_dir = _find_dir(course_dir, item.module_slug, item.module_index)
        lesson_dir = (
            _find_dir(module_dir, item.lesson_slug, item.lesson_index)
            if module_dir
            else None
        )
        item_dir = (
            _find_item_dir(lesson_dir, item, claimed_item_dirs) if lesson_dir else None
        )
        cached_item = cached.get(item.id)

        if item.locked:
            result = {
                'status': 'ACCESS-RESTRICTED',
                'reason': 'item is locked for this account',
                'expected_output': '',
                'actual_output': [],
                'missing_assets': [],
                'content': {},
            }
        elif item.type in EXTERNAL_TYPES:
            result = {
                'status': 'ACCESS-RESTRICTED'
                if item.type == 'ungradedLti'
                else 'UNSUPPORTED',
                'reason': EXTERNAL_TYPES[item.type],
                'expected_output': '',
                'actual_output': [
                    _relative(os.path.join(item_dir, name), course_dir)
                    for name in sorted(_file_names(item_dir))
                ]
                if item_dir
                else [],
                'missing_assets': [],
                'content': {},
            }
        elif item.type == 'lecture':
            result = _check_lecture(item, item_dir, cached_item, course_dir)
        elif item.type == 'supplement':
            result = _check_html_item(item, item_dir, cached_item, course_dir)
        elif item.type in QUIZ_TYPES:
            if item_dir is None:
                result = {
                    'status': 'UNSUPPORTED',
                    'reason': 'quiz was not crawled or downloaded (use --quiz)',
                    'expected_output': '01@%s.html' % _slug_prefix(item.slug),
                    'actual_output': [],
                    'missing_assets': [],
                    'content': {},
                }
            else:
                result = _check_html_item(item, item_dir, cached_item, course_dir)
        else:
            result = {
                'status': 'UNSUPPORTED',
                'reason': 'unsupported item type: %s' % item.type,
                'expected_output': '',
                'actual_output': [],
                'missing_assets': [],
                'content': {},
            }

        entries.append(
            {
                'module_id': item.module_id,
                'module_title': item.module_title,
                'module_index': item.module_index,
                'lesson_id': item.lesson_id,
                'lesson_title': item.lesson_title,
                'lesson_index': item.lesson_index,
                'position': item.position,
                'id': item.id,
                'title': item.title,
                'slug': item.slug,
                'type': item.type,
                'online_available': not item.locked,
                'download_status': result['status'],
                'verification_result': result['status'],
                'expected_output': result['expected_output'],
                'actual_output': result['actual_output'],
                'missing_assets': result['missing_assets'],
                'failure_reason': result['reason'],
                'content': result['content'],
            }
        )

    totals = {status: 0 for status in STATUS_VALUES}
    for entry in entries:
        totals[entry['download_status']] += 1
    missing = [
        entry
        for entry in entries
        if entry['download_status'] in {'MISSING', 'PARTIAL'}
    ]
    return {
        'course': {
            'id': inventory.course_id,
            'slug': inventory.slug,
            'title': inventory.title,
            'inventory_source': inventory.source,
            'inventory_note': inventory.note,
        },
        'source_directory': course_dir,
        'total_items': len(entries),
        'totals': totals,
        'complete': totals['MISSING'] == 0 and totals['PARTIAL'] == 0,
        'items': entries,
        'missing': [
            {
                'id': entry['id'],
                'title': entry['title'],
                'type': entry['type'],
                'status': entry['download_status'],
                'reason': entry['failure_reason'],
                'missing_assets': entry['missing_assets'],
            }
            for entry in missing
        ],
    }


def verify_and_report(
    course_dir,
    *,
    cookies_file=None,
    inventory=None,
    cached=None,
    report_path=None,
    print_summary=True,
):
    """Run the audit, write the JSON report and return ``(report, code)``."""

    if inventory is None:
        inventory = (
            fetch_inventory(
                cookies_file, os.path.basename(os.path.normpath(course_dir))
            )
            if cookies_file
            else cached_inventory(course_dir)
        )
    report = verify_course(course_dir, inventory, cached=cached)
    if report_path:
        os.makedirs(os.path.dirname(report_path) or '.', exist_ok=True)
        with open(report_path, 'w', encoding='UTF-8') as ofs:
            json.dump(report, ofs, indent=2, ensure_ascii=False)
            ofs.write('\n')
    if print_summary:
        totals = report['totals']
        print(
            'Course completeness: %s'
            % report['course']['title']
        )
        print(
            '  items=%d complete=%d partial=%d missing=%d unsupported=%d '
            'restricted=%d inventory=%s'
            % (
                report['total_items'],
                totals['COMPLETE'],
                totals['PARTIAL'],
                totals['MISSING'],
                totals['UNSUPPORTED'],
                totals['ACCESS-RESTRICTED'],
                report['course']['inventory_source'],
            )
        )
        for entry in report['missing']:
            print(
                '  %s %s [%s]: %s'
                % (entry['status'], entry['title'], entry['type'], entry['reason'])
            )
        if report_path:
            print('  report: %s' % report_path)
    return report, 0 if report['complete'] else 1
