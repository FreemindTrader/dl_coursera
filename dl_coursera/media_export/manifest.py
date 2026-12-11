"""Media-library manifest reading, writing and source fingerprints."""

import datetime
import hashlib
import json
import os

from . import naming

MANIFEST_NAME = 'media-library.json'
VERSION = 1


def manifest_path(output_dir):
    return os.path.join(output_dir, MANIFEST_NAME)


def empty(profile=None):
    return {
        'version': VERSION,
        'generated_at': None,
        'profile': profile,
        'entries': [],
    }


def load(output_dir):
    path = manifest_path(output_dir)
    if not os.path.isfile(naming.fs_path(path)):
        return empty()
    try:
        with open(naming.fs_path(path), encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError):
        return empty()
    if not isinstance(payload, dict):
        return empty()
    if not isinstance(payload.get('entries'), list):
        payload['entries'] = []
    payload.setdefault('version', VERSION)
    payload.setdefault('profile', None)
    payload.setdefault('generated_at', None)
    return payload


def save(output_dir, payload):
    os.makedirs(naming.fs_path(output_dir), exist_ok=True)
    payload = dict(payload)
    payload['version'] = VERSION
    payload['generated_at'] = (
        datetime.datetime.now(datetime.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace('+00:00', 'Z')
    )
    path = manifest_path(output_dir)
    temporary = path + '.part'
    with open(naming.fs_path(temporary), 'w', encoding='UTF-8') as ofs:
        json.dump(payload, ofs, indent=2, ensure_ascii=False)
        ofs.write('\n')
    os.replace(naming.fs_path(temporary), naming.fs_path(path))
    return path


def fingerprint(path, chunk_size=1024 * 1024):
    """Cheap but change-sensitive fingerprint of one source file."""

    stat = os.stat(naming.fs_path(path))
    digest = hashlib.sha256()
    digest.update(str(stat.st_size).encode('ascii'))
    digest.update(b':')
    digest.update(str(stat.st_mtime_ns).encode('ascii'))
    with open(naming.fs_path(path), 'rb') as ifs:
        head = ifs.read(chunk_size)
        digest.update(head)
        if stat.st_size > chunk_size * 2:
            ifs.seek(-chunk_size, os.SEEK_END)
            digest.update(ifs.read(chunk_size))
    return digest.hexdigest()


def entry_key(entry):
    return (
        str(entry.get('course_slug') or ''),
        int(entry.get('season') or 0),
        int(entry.get('episode') or 0),
    )


def index_entries(payload):
    indexed = {}
    for entry in payload.get('entries') or []:
        try:
            indexed[entry_key(entry)] = entry
        except (TypeError, ValueError):
            continue
    return indexed


def replace_entries(payload, course_slug, entries):
    """Replace one course's entries while keeping unrelated courses."""

    kept = [
        entry
        for entry in payload.get('entries') or []
        if str(entry.get('course_slug') or '') != course_slug
    ]
    payload['entries'] = kept + list(entries)
    payload['entries'].sort(
        key=lambda entry: (
            str(entry.get('course_title') or '').casefold(),
            int(entry.get('season') or 0),
            int(entry.get('episode') or 0),
        )
    )
    return payload


def relative(path, output_dir):
    return os.path.relpath(path, output_dir).replace(os.sep, '/')
