import os
import tempfile

import dl_coursera


def format_dict(d):
    return ', '.join(['%s=%s' % (k, v) for k, v in d.items()])


def change_ext(filename, ext):
    return os.path.splitext(filename)[0] + ('' if ext == '' else '.' + ext)


def safe_component(name, *, max_length=100):
    """Keep filename components under Windows' 255-character per-component limit.

    Long Coursera asset URLs embed expiry/hmac text in the basename; a short hash keeps
    names unique while the stored HTML references are rewritten to match.
    """
    import hashlib

    name = str(name)
    if len(name) <= max_length:
        return name
    digest = hashlib.sha1(name.encode('utf-8')).hexdigest()[:12]
    stem, dot, ext = name.rpartition('.')
    if not stem or len(ext) > 8:
        stem, ext = name, ''
    keep = max(8, max_length - len(digest) - len(ext) - 2)
    return '%s-%s%s' % (stem[:keep], digest, ('.' + ext) if ext else '')


def url_basename(url, *, _d={}):
    import re
    from urllib.parse import urlparse

    if _d.get('pat') is None:
        _d['pat'] = re.compile(r'([^/]*)$')

    match = _d['pat'].search(urlparse(url).path)
    return safe_component(match.group(1))


class TmpFile:
    def __init__(self, suffix=None, prefix=None, dir=None):
        self._suffix = suffix
        self._prefix = prefix
        self._dir = dir

    def __enter__(self):
        fd, filename = tempfile.mkstemp(self._suffix, self._prefix, self._dir)
        os.close(fd)

        self._filename = filename
        return filename

    def __exit__(self, exc_type, exc_value, traceback):
        # os.remove(self._filename)
        pass


def parse_version(s: str):
    return [int(_) for _ in s.split('.')]


def get_latest_app_version():
    import requests

    resp = requests.get('https://pypi.org/pypi/dl-coursera/json')
    d = resp.json()

    return parse_version(max(d['releases'].keys()))


def get_current_app_version():
    return parse_version(dl_coursera.app_version)
