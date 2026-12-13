"""Read-only Coursera web API access using the configured cookies file.

Cookie values are used only to build request headers sent to coursera.org. They are never
logged, returned by the API, or stored anywhere other than the configured cookies file.

Endpoint shapes follow the public Coursera web API as observed in the upstream
coursera-dl-gui client (idea-level reuse; no upstream source is copied).
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .. import config

COURSERA_BASE = 'https://www.coursera.org'
USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
)
REQUEST_TIMEOUT = 30
BATCH_SIZE = 20
ENROLLED_CACHE_TTL = 120
ENROLLMENT_URL = (
    COURSERA_BASE + '/api/memberships.v1?includes=courseId&q=byUser'
    '&userId={user_id}&limit=100'
)
COURSE_FIELDS_URL = (
    COURSERA_BASE + '/api/courses.v1?ids={ids}'
    '&fields=name,slug,description,photoUrl,promoPhoto,partnerIds,s12nIds'
    '&includes=partnerIds,s12nIds'
    '&fields=partners.v1(name,squareLogo)'
)
COURSE_SLUG_URL = (
    COURSERA_BASE + '/api/courses.v1?q=slug&slug={slug}'
    '&fields=name,slug,description,photoUrl,promoPhoto,partnerIds&includes=partnerIds'
    '&fields=partners.v1(name,squareLogo)'
)
SPECIALIZATION_SLUG_URL = (
    COURSERA_BASE + '/api/onDemandSpecializations.v1?q=slug&slug={slug}'
    '&includes=courseIds,partnerIds&fields=courseIds,name,slug,description,logo,photoUrl'
    ',promoPhoto,partnerIds,partners.v1(name,squareLogo)'
    ',courses.v1(name,slug,description,photoUrl,promoPhoto)'
)
SPECIALIZATION_IDS_URL = (
    COURSERA_BASE + '/api/onDemandSpecializations.v1?ids={ids}'
    '&includes=courseIds,partnerIds&fields=courseIds,name,slug,description,logo,photoUrl'
    ',promoPhoto,partnerIds,partners.v1(name,squareLogo)'
)

_enrolled_cache: dict = {'courses': None, 'fetched_at': 0.0}

# Public course/specialization cover photos, cached to keep Coursera API traffic low.
PHOTO_CACHE_TTL_SECONDS = 86400
PHOTO_NEGATIVE_TTL_SECONDS = 3600
_photo_cache: dict[str, tuple[float, str | None]] = {}
_photo_cache_lock = threading.Lock()


class CourseraApiError(ValueError):
    pass


class CourseraAuthError(CourseraApiError):
    pass


def parse_cookie_text(text: str) -> dict[str, str]:
    """Parse a Netscape cookie file or a Cookie header into name -> value pairs.

    Values are returned for header construction only and must never be logged.
    """
    cookies: dict[str, str] = {}
    for raw in (text or '').splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            # "#HttpOnly_..." marks a real Netscape entry; other comments are ignorable.
            if line.startswith('#HttpOnly_'):
                line = line[len('#HttpOnly_'):]
            else:
                continue
        fields = line.split('\t')
        if len(fields) >= 7:
            cookies[fields[5].strip()] = fields[6].strip()
            continue
        if '=' in line:
            for pair in line.split(';'):
                name, _, value = pair.strip().partition('=')
                if name and value:
                    cookies[name.strip()] = value.strip()
    return cookies


def save_cookie_text(cookies_path: str, text: str) -> None:
    """Validate pasted cookie text and write it to the configured cookies file.

    The file is written atomically. The content itself is never logged or echoed back.
    """
    cookies = parse_cookie_text(text)
    if 'CAUTH' not in cookies:
        raise CourseraApiError(
            'The pasted cookies do not contain a CAUTH value. Copy the whole cookie file '
            'or the document.cookie header from an authenticated Coursera session.'
        )
    path = Path(cookies_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(path)


def cookies_path_for(settings: dict[str, str]) -> str:
    from .settings import path_setting

    return path_setting(settings, 'cookies_path')


def _http_get_json(url: str, headers: dict[str, str]) -> tuple[int, object]:
    request = urllib.request.Request(url, headers=headers, method='GET')
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.status, json.loads(response.read().decode('utf-8', 'replace'))
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise CourseraApiError('Could not reach coursera.org: %s' % exc) from exc


def _headers(cookies: dict[str, str]) -> dict[str, str]:
    header = '; '.join('%s=%s' % (name, value) for name, value in cookies.items())
    headers = {
        'Cookie': header,
        'User-Agent': USER_AGENT,
        'X-Requested-With': 'XMLHttpRequest',
        'X-Coursera-Application': 'ondemand',
        'Accept': 'application/json',
    }
    csrf = cookies.get('CSRF3-Token') or cookies.get('CSRF3')
    if csrf:
        headers['X-CSRF3-Token'] = csrf
    return headers


def load_cookies(cookies_path: str) -> dict[str, str]:
    path = Path(cookies_path).expanduser()
    if not path.is_file():
        raise CourseraApiError(
            'Cookies file not found. Import your Coursera cookies in Settings first.'
        )
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError as exc:
        raise CourseraApiError('Could not read the cookies file.') from exc
    return parse_cookie_text(text)


def check_session(cookies_path: str) -> dict:
    """Validate the cookie session against adminUserPermissions.v1."""
    cookies = load_cookies(cookies_path)
    if not cookies:
        raise CourseraApiError('The cookies file does not contain any cookies.')
    status, data = _http_get_json(COURSERA_BASE + '/api/adminUserPermissions.v1?q=my', _headers(cookies))
    if status in (401, 403):
        raise CourseraAuthError('The Coursera session cookie is invalid or expired.')
    if status != 200 or not isinstance(data, dict):
        raise CourseraApiError('Coursera returned HTTP %s for the session check.' % status)
    elements = data.get('elements') or []
    user_id = None
    if elements and isinstance(elements[0], dict):
        user_id = str(elements[0].get('id') or '') or None
    if user_id is None:
        raise CourseraAuthError('Coursera did not recognize this session.')
    return {'authenticated': True, 'user_id': user_id}


def _partner_map(data: dict) -> dict[str, dict]:
    partners = {}
    linked = (data.get('linked') or {}).get('partners.v1') or []
    for partner in linked:
        if isinstance(partner, dict) and partner.get('id'):
            partners[partner['id']] = {
                'name': partner.get('name'),
                'logo': partner.get('squareLogo'),
            }
    return partners


def _course_element(element: dict, partners: dict) -> dict | None:
    if not isinstance(element, dict) or not element.get('slug'):
        return None
    partner_name = None
    partner_ids = element.get('partnerIds') or []
    if partner_ids and partners.get(partner_ids[0]):
        partner_name = partners[partner_ids[0]]['name']
    photo = element.get('photoUrl') or element.get('promoPhoto')
    return {
        'id': str(element.get('id') or element['slug']),
        'slug': str(element['slug']),
        'title': str(element.get('name') or element['slug']),
        'description': str(element.get('description') or ''),
        'photo_url': photo,
        'partner_name': partner_name,
    }


def _course_details(cookies: dict[str, str], course_ids: list[str]) -> list[dict]:
    """Fetch course metadata (incl. parent specialization ids) for Coursera course ids."""
    courses: list[dict] = []
    for start in range(0, len(course_ids), BATCH_SIZE):
        chunk = course_ids[start:start + BATCH_SIZE]
        batch_status, batch = _http_get_json(
            COURSE_FIELDS_URL.format(ids=','.join(chunk)), _headers(cookies)
        )
        if batch_status != 200 or not isinstance(batch, dict):
            continue
        partners = _partner_map(batch)
        for element in batch.get('elements') or []:
            course = _course_element(element, partners)
            if course:
                s12n_ids = element.get('s12nIds') or []
                course['s12n_ids'] = [str(item) for item in s12n_ids if isinstance(item, str)]
                courses.append(course)
    return courses


def _specialization_details(cookies: dict[str, str], s12n_ids: list[str]) -> list[dict]:
    """Fetch specialization/certificate metadata (incl. member course ids) by ids."""
    programs: list[dict] = []
    for start in range(0, len(s12n_ids), BATCH_SIZE):
        chunk = s12n_ids[start:start + BATCH_SIZE]
        batch_status, batch = _http_get_json(
            SPECIALIZATION_IDS_URL.format(ids=','.join(chunk)), _headers(cookies)
        )
        if batch_status != 200 or not isinstance(batch, dict):
            continue
        partners = _partner_map(batch)
        for element in batch.get('elements') or []:
            if not isinstance(element, dict) or not element.get('slug'):
                continue
            partner_name = None
            partner_ids = element.get('partnerIds') or []
            if partner_ids and partners.get(partner_ids[0]):
                partner_name = partners[partner_ids[0]]['name']
            photo = element.get('promoPhoto') or element.get('logo') or element.get('photoUrl')
            programs.append({
                'id': str(element.get('id') or element['slug']),
                'slug': str(element['slug']),
                'title': str(element.get('name') or element['slug']),
                'description': str(element.get('description') or ''),
                'photo_url': photo,
                'partner_name': partner_name,
                'course_ids': [str(item) for item in element.get('courseIds') or []],
            })
    return programs


def fetch_enrolled(cookies_path: str, force: bool = False) -> dict:
    """Return the user's Coursera enrollments as ``{'courses': [...], 'programs': [...]}``.

    Courses come from memberships.v1. Coursera creates only one course membership per
    specialization for progressive ("subscribe to the certificate") enrollments, so each
    course's parent specializations are resolved via ``s12nIds`` and expanded into program
    entries that carry every member course of the program.
    """
    now = time.monotonic()
    if not force and _enrolled_cache['courses'] is not None:
        if now - _enrolled_cache['fetched_at'] < ENROLLED_CACHE_TTL:
            cached = _enrolled_cache['courses']
            return {'courses': list(cached), 'programs': list(_enrolled_cache.get('programs') or [])}

    session = check_session(cookies_path)
    status, data = _http_get_json(
        ENROLLMENT_URL.format(user_id=session['user_id']), _headers(load_cookies(cookies_path))
    )
    if status != 200 or not isinstance(data, dict):
        raise CourseraApiError('Coursera returned HTTP %s for your enrollments.' % status)
    course_ids = []
    for element in data.get('elements') or []:
        if isinstance(element, dict) and element.get('courseId'):
            course_ids.append(str(element['courseId']))

    cookies = load_cookies(cookies_path)
    courses = _course_details(cookies, course_ids)
    # memberships may repeat; dedupe by slug preserving order
    seen: set[str] = set()
    unique_courses: list[dict] = []
    for course in courses:
        if course['slug'] not in seen:
            seen.add(course['slug'])
            unique_courses.append(course)
    courses = unique_courses

    detail_by_id = {course['id']: course for course in courses}

    programs: list[dict] = []
    s12n_ids = sorted({item for course in courses for item in course.get('s12n_ids', [])})
    if s12n_ids:
        specs = _specialization_details(cookies, s12n_ids)
        member_ids = {
            member_id
            for spec in specs
            for member_id in spec['course_ids']
            if member_id not in detail_by_id
        }
        if member_ids:
            for course in _course_details(cookies, sorted(member_ids)):
                detail_by_id[course['id']] = course
        seen_programs: set[str] = set()
        for spec in specs:
            if spec['slug'] in seen_programs:
                continue
            seen_programs.add(spec['slug'])
            members = []
            for member_id in spec['course_ids']:
                course = detail_by_id.get(member_id)
                if course:
                    members.append({key: value for key, value in course.items() if key != 's12n_ids'})
            programs.append({
                'slug': spec['slug'],
                'title': spec['title'],
                'description': spec['description'],
                'photo_url': spec['photo_url'],
                'partner_name': spec['partner_name'],
                'course_count': len(spec['course_ids']),
                'courses': members,
            })

    _enrolled_cache['courses'] = list(courses)
    _enrolled_cache['programs'] = list(programs)
    _enrolled_cache['fetched_at'] = time.monotonic()
    return {'courses': list(courses), 'programs': list(programs)}


def invalidate_enrolled_cache() -> None:
    _enrolled_cache['courses'] = None
    _enrolled_cache['fetched_at'] = 0.0


def inspect_slug(cookies_path: str, slug: str) -> dict:
    """Inspect a course or specialization slug and return normalized details."""
    slug = (slug or '').strip().lower()
    if not re.match(r'^[a-z0-9][a-z0-9-]{1,120}$', slug):
        raise CourseraApiError('The slug is not valid: %s' % slug)
    cookies = load_cookies(cookies_path)
    headers = _headers(cookies)

    status, data = _http_get_json(COURSE_SLUG_URL.format(slug=slug), headers)
    if status == 200 and isinstance(data, dict):
        partners = _partner_map(data)
        for element in data.get('elements') or []:
            course = _course_element(element, partners)
            if course:
                return {'type': 'course', 'slug': slug, **course, 'courses': []}

    status, data = _http_get_json(SPECIALIZATION_SLUG_URL.format(slug=slug), headers)
    if status == 200 and isinstance(data, dict):
        elements = data.get('elements') or []
        element = elements[0] if elements and isinstance(elements[0], dict) else None
        if element:
            partners = _partner_map(data)
            partner_name = None
            partner_ids = element.get('partnerIds') or []
            if partner_ids and partners.get(partner_ids[0]):
                partner_name = partners[partner_ids[0]]['name']
            child_courses = []
            by_id = {}
            for child in (data.get('linked') or {}).get('courses.v1') or []:
                if isinstance(child, dict) and child.get('id'):
                    by_id[str(child['id'])] = child
            for child_id in element.get('courseIds') or []:
                child = by_id.get(str(child_id)) or {}
                item = _course_element(child, {}) or {
                    'id': str(child_id),
                    'slug': '',
                    'title': '',
                    'description': '',
                    'photo_url': None,
                    'partner_name': None,
                }
                child_courses.append(item)
            photo = element.get('photoUrl') or element.get('promoPhoto') or element.get('logo')
            return {
                'type': 'specialization',
                'slug': slug,
                'id': str(element.get('id') or slug),
                'title': str(element.get('name') or slug),
                'description': str(element.get('description') or ''),
                'photo_url': photo,
                'partner_name': partner_name,
                'courses': child_courses,
            }

    raise CourseraApiError('No Coursera course or specialization matches "%s".' % slug)


def session_status(settings: dict[str, str]) -> dict:
    """Best-effort session status for the UI; errors are reported, never raised."""
    path = cookies_path_for(settings)
    exists = Path(path).expanduser().is_file() if path else False
    result = {'cookies_path': path, 'cookies_exists': exists, 'authenticated': False, 'user_id': None, 'error': None}
    if not exists:
        result['error'] = 'Cookies file is missing. Import Coursera cookies to enable downloads.'
        return result
    try:
        result.update(check_session(path))
    except CourseraApiError as exc:
        result['error'] = str(exc)
    return result


def fetch_photo_url(slug: str, kind: str = 'course') -> str | None:
    """Return Coursera's public cover image URL for a course or specialization slug.

    Uses the public Coursera API without authentication (no cookies read or sent). Results
    (including negative results) are cached to keep Coursera traffic low.
    """
    slug = (slug or '').strip().lower()
    if not re.match(r'^[a-z0-9][a-z0-9-]{1,120}$', slug):
        return None
    now = time.monotonic()
    with _photo_cache_lock:
        cached = _photo_cache.get(slug)
        if cached is not None:
            cached_at, url = cached
            ttl = PHOTO_CACHE_TTL_SECONDS if url else PHOTO_NEGATIVE_TTL_SECONDS
            if now - cached_at < ttl:
                return url

    headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    urls: list[str] = []
    if kind == 'program':
        urls.append(
            COURSERA_BASE
            + '/api/onDemandSpecializations.v1?q=slug&slug={slug}&fields=photoUrl,promoPhoto,logo'.format(slug=slug)
        )
    urls.append(
        COURSERA_BASE
        + '/api/courses.v1?q=slug&slug={slug}&fields=photoUrl,promoPhoto'.format(slug=slug)
    )
    if kind != 'program':
        urls.append(
            COURSERA_BASE
            + '/api/onDemandSpecializations.v1?q=slug&slug={slug}&fields=photoUrl,promoPhoto,logo'.format(slug=slug)
        )

    photo: str | None = None
    for url in urls:
        try:
            status, data = _http_get_json(url, headers)
        except CourseraApiError:
            continue
        if status != 200 or not isinstance(data, dict):
            continue
        for element in data.get('elements') or []:
            if not isinstance(element, dict):
                continue
            candidate = element.get('photoUrl') or element.get('promoPhoto') or element.get('logo')
            if candidate:
                photo = str(candidate)
                break
        if photo:
            break

    with _photo_cache_lock:
        _photo_cache[slug] = (now, photo)
    return photo
