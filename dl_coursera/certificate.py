"""Professional Certificate metadata discovery and offline cache.

The Coursera downloader keeps crawl structure; this module adds the public
certificate and course metadata needed for series-level media-library
metadata (title, description, partner, artwork URL and course order).
Signed URLs and cookies are never written to the cache.
"""

import datetime
import json
import logging
import os

import requests

from .Crawler import Crawler, login
from .define import URL_COURSE_1, URL_ROOT, URL_SPEC

CACHE_NAME = 'certificate.json'
CERTIFICATE_PATH = 'professional-certificates'

_ITEM_PATHS = {
    'lecture': 'lecture',
    'supplement': 'supplement',
    'staffgraded': 'exam',
    'ungradedassignment': 'exam',
    'quiz': 'exam',
    'assessopensinglepage': 'exam',
}


def certificate_url(slug):
    return '%s/%s/%s' % (URL_ROOT, CERTIFICATE_PATH, slug)


def course_url(slug):
    return '%s/learn/%s' % (URL_ROOT, slug)


def lesson_url(course_slug, item_type=None, item_slug=None):
    """Return the public Coursera URL for a lesson when it can be built."""

    if not course_slug or not item_slug:
        return ''
    path = _ITEM_PATHS.get(str(item_type or '').strip().casefold(), '')
    if not path:
        return course_url(course_slug)
    return '%s/learn/%s/%s/%s' % (URL_ROOT, course_slug, path, item_slug)


def cache_path(certificate_dir):
    return os.path.join(certificate_dir, '.cache', CACHE_NAME)


def _clean(value):
    return ' '.join(str(value or '').split())


def _premiered(launched_at):
    if not launched_at:
        return ''
    try:
        moment = datetime.datetime.fromtimestamp(
            float(launched_at) / 1000.0, datetime.timezone.utc
        )
    except (TypeError, ValueError, OSError):
        return ''
    return moment.date().isoformat()


def _partner_names(payload):
    return {
        str(partner.get('id')): _clean(partner.get('name'))
        for partner in (payload.get('linked', {}).get('partners.v1') or [])
        if partner.get('name')
    }


def fetch(certificate_slug, cookies_file=None):
    """Fetch certificate structure and public metadata from Coursera."""

    with requests.Session() as sess:
        login(sess, cookies_file=cookies_file)
        payload = Crawler._get(sess, URL_SPEC(certificate_slug))
        if 'elements' not in payload:
            raise ValueError(
                'certificate does not exist or is not accessible: %s'
                % certificate_slug
            )
        spec = payload['elements'][0]
        partners = _partner_names(payload)
        partner_ids = spec.get('partnerIds') or []
        if isinstance(partner_ids, str):
            partner_ids = [partner_ids]
        partner = ''
        for partner_id in partner_ids:
            if partners.get(str(partner_id)):
                partner = partners[str(partner_id)]
                break

        courses_by_id = {
            str(course.get('id')): course
            for course in (payload.get('linked', {}).get('courses.v1') or [])
        }
        courses = []
        for order, course_id in enumerate(spec.get('courseIds') or [], start=1):
            raw = courses_by_id.get(str(course_id)) or {}
            course_slug = str(raw.get('slug') or '')
            description = _clean(raw.get('description'))
            logo_url = ''
            poster_url = ''
            if course_slug:
                try:
                    response = Crawler._get(sess, URL_COURSE_1(course_slug))
                    course_element = response['elements'][0]
                except Exception as exc:
                    logging.warning(
                        '[certificate] cannot read course %s: %s',
                        course_slug,
                        exc,
                    )
                else:
                    logo_url = str(course_element.get('brandingImage') or '')
                    poster_url = str(course_element.get('promoPhoto') or '')
                    description = description or _clean(
                        course_element.get('description')
                    )
            courses.append(
                {
                    'id': str(raw.get('id') or course_id),
                    'slug': course_slug,
                    'title': _clean(raw.get('name')) or course_slug,
                    'description': description,
                    'order': order,
                    'logo_url': logo_url,
                    'poster_url': poster_url,
                    'url': course_url(course_slug),
                }
            )

    return {
        'id': str(spec.get('id') or ''),
        'slug': str(spec.get('slug') or certificate_slug),
        'title': _clean(spec.get('name')) or certificate_slug,
        'description': _clean(spec.get('description')),
        'tagline': _clean(spec.get('tagline')),
        'partner': partner,
        'logo_url': str(spec.get('logo') or ''),
        'launched_at': spec.get('launchedAt'),
        'premiered': _premiered(spec.get('launchedAt')),
        'url': certificate_url(spec.get('slug') or certificate_slug),
        'courses': courses,
    }


def write_cache(certificate_dir, payload):
    path = cache_path(certificate_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + '.part'
    with open(temporary, 'w', encoding='UTF-8') as ofs:
        json.dump(payload, ofs, indent=2, ensure_ascii=False)
        ofs.write('\n')
    os.replace(temporary, path)
    return path


def load_cache(certificate_dir):
    path = cache_path(certificate_dir)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError) as exc:
        logging.warning('[certificate] cannot read %s: %s', path, exc)
        return None
    return payload if isinstance(payload, dict) else None


def fetch_and_cache(certificate_slug, certificate_dir, cookies_file=None):
    """Fetch live certificate metadata and cache it under the download root."""

    payload = fetch(certificate_slug, cookies_file=cookies_file)
    write_cache(certificate_dir, payload)
    return payload
