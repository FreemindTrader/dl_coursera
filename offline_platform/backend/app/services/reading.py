"""Sanitised rendering of downloaded reading HTML.

Scripts are removed, remote resources are dropped, local references are rewritten to the
platform asset endpoint. The result is displayed inside a sandboxed iframe, never injected
into the application DOM.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

from bs4 import BeautifulSoup

from ..security import UnsafePath, resolve_within

READING_STYLE = """
html { background: #fff; }
body { margin: 0 auto; max-width: 860px; padding: 32px 24px 64px; color: #1f2937;
  font-family: "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif;
  font-size: 17px; line-height: 1.7; }
h1, h2, h3, h4 { color: #111827; line-height: 1.3; margin: 1.4em 0 .6em; }
h1 { font-size: 1.9rem; } h2 { font-size: 1.5rem; } h3 { font-size: 1.2rem; }
p, li { margin: .6em 0; }
img, video, svg { max-width: 100%; height: auto; }
table { border-collapse: collapse; margin: 1.2em 0; width: 100%; font-size: .95em; }
th, td { border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; vertical-align: top; }
pre, code { font-family: Consolas, "Courier New", monospace; background: #f3f4f6; }
pre { padding: 12px 14px; overflow-x: auto; border-radius: 8px; }
code { padding: 1px 4px; border-radius: 4px; }
blockquote { border-left: 3px solid #cbd5e1; margin: 1em 0; padding-left: 14px; color: #475569; }
a { color: #174bb4; }
"""


def _local_url(course_id: int, relative: str) -> str:
    return '/api/library/courses/%s/asset/%s' % (
        course_id,
        quote(relative.replace('\\', '/'), safe='/'),
    )


def _relative_to(course_dir: Path, target: Path) -> str | None:
    try:
        resolved = resolve_within(course_dir, target)
    except UnsafePath:
        return None
    if not resolved.is_file():
        return None
    return resolved.relative_to(course_dir.resolve()).as_posix()


def sanitize_html(raw: str, course_id: int, course_dir: Path, html_path: Path) -> str:
    soup = BeautifulSoup(raw, 'lxml')

    for tag in soup(['script', 'iframe', 'object', 'embed', 'form', 'base', 'noscript']):
        tag.decompose()

    for tag in soup.find_all(True):
        for attribute in list(tag.attrs):
            if attribute.lower().startswith('on'):
                del tag.attrs[attribute]
        for remote in ('srcset', 'action', 'formaction', 'srcdoc'):
            tag.attrs.pop(remote, None)

    for tag in soup.find_all(['img', 'source', 'video', 'audio', 'track']):
        source = tag.get('src')
        if not source:
            continue
        if source.startswith('data:'):
            continue
        if re.match(r'^[a-z]+://', source, re.IGNORECASE) or source.startswith('//'):
            del tag['src']
            tag['data-remote'] = 'blocked'
            continue
        if source.startswith('/') or source.startswith('#'):
            del tag['src']
            continue
        target = (html_path.parent / source).resolve()
        relative = _relative_to(course_dir, target)
        if relative:
            tag['src'] = _local_url(course_id, relative)
        else:
            del tag['src']

    for tag in soup.find_all('link'):
        if tag.get('rel') and 'stylesheet' in (tag.get('rel') or []):
            href = tag.get('href') or ''
            if re.match(r'^[a-z]+://', href, re.IGNORECASE) or href.startswith('//'):
                tag.decompose()
                continue
            target = (html_path.parent / href).resolve()
            relative = _relative_to(course_dir, target)
            if relative:
                tag['href'] = _local_url(course_id, relative)
            else:
                tag.decompose()

    for tag in soup.find_all('a'):
        href = tag.get('href') or ''
        if not href or href.startswith('#'):
            continue
        if href.startswith(('mailto:', 'tel:')):
            continue
        if re.match(r'^[a-z]+://', href, re.IGNORECASE) or href.startswith('//'):
            tag['target'] = '_blank'
            tag['rel'] = 'noreferrer noopener'
            continue
        target = (html_path.parent / href.split('#', 1)[0]).resolve()
        relative = _relative_to(course_dir, target)
        if relative:
            tag['href'] = _local_url(course_id, relative)
        else:
            del tag['href']

    head = soup.find('head')
    if head is None:
        head = soup.new_tag('head')
        if soup.html:
            soup.html.insert(0, head)
        else:
            soup.insert(0, head)
    charset = soup.new_tag('meta')
    charset['charset'] = 'utf-8'
    head.insert(0, charset)
    referrer = soup.new_tag('meta')
    referrer['name'] = 'referrer'
    referrer['content'] = 'no-referrer'
    head.insert(1, referrer)
    style = soup.new_tag('style')
    style.string = READING_STYLE
    head.append(style)

    return '<!doctype html>\n' + str(soup)


def extract_text(raw: str) -> str:
    """Plain-text transcript from a downloaded reading page."""
    soup = BeautifulSoup(raw, 'lxml')
    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()
    text = soup.get_text('\n')
    lines = [line.strip() for line in text.splitlines()]
    compact: list[str] = []
    for line in lines:
        if line:
            compact.append(line)
    return '\n'.join(compact)
