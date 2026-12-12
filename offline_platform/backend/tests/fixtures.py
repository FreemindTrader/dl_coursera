"""Synthetic course archives.

These fixtures exercise importer behaviour. They are clearly synthetic and are never used as
substitutes for the real-archive acceptance test in test_real_archive.py.
"""
from __future__ import annotations

import json
from pathlib import Path

SYNTHETIC_CRAWL = {
    'type': 'Course',
    'id': 'course-demo-id',
    'name': 'Demo Course',
    'slug': 'demo-course',
    'description': 'A synthetic course used by importer tests.',
    'modules': [
        {
            'id': 'module-1',
            'name': 'Getting Started',
            'slug': 'getting-started',
            'lessons': [
                {
                    'id': 'lesson-1',
                    'name': 'Welcome',
                    'slug': 'welcome',
                    'items': [
                        {
                            'type': 'Lecture',
                            'id': 'item-video',
                            'name': 'Intro Video',
                            'slug': 'intro-video',
                        },
                        {
                            'type': 'Supplement',
                            'id': 'item-reading',
                            'name': 'Reading One',
                            'slug': 'reading-one',
                        },
                        {
                            'type': 'Quiz',
                            'id': 'item-quiz',
                            'name': 'Practice Quiz',
                            'slug': 'practice-quiz',
                        },
                    ],
                }
            ],
        },
        {
            'id': 'module-2',
            'name': 'Advanced',
            'slug': 'advanced',
            'lessons': [
                {
                    'id': 'lesson-2',
                    'name': 'Handout Lesson',
                    'slug': 'handout',
                    'items': [
                        {
                            'type': 'Supplement',
                            'id': 'item-handout',
                            'name': 'Handout',
                            'slug': 'handout',
                        }
                    ],
                }
            ],
        },
    ],
}


def make_course(root: Path) -> Path:
    course = root / 'demo-course'
    cache = course / '.cache'
    cache.mkdir(parents=True, exist_ok=True)
    (cache / 'crawl.json').write_text(json.dumps(SYNTHETIC_CRAWL), encoding='utf-8')

    module = course / '01@getting-started'
    lesson = module / '01@welcome'
    video = lesson / '01@intro-video'
    video.mkdir(parents=True)
    (video / '01@.mp4').write_bytes(b'\x00' * 32)
    (video / '01@.en.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nHello\n', encoding='utf-8')

    reading = lesson / '02@reading-one'
    reading.mkdir(parents=True)
    (reading / '01@reading-one.html').write_text(
        '<html><head><link rel="stylesheet" href="notes.css">'
        '<script>window.bad = true;</script></head><body>'
        '<h1>Reading</h1><p>Hello reader</p>'
        '<img src="image.png" alt="local"><img src="https://example.com/remote.png" alt="remote">'
        '<a href="https://www.coursera.org/learn/demo">Reference</a>'
        '<script src="https://example.com/tracker.js"></script>'
        '</body></html>',
        encoding='utf-8',
    )
    (reading / 'notes.css').write_text('body { color: #111; }', encoding='utf-8')
    (reading / '01@reading-one.mp3').write_bytes(b'ID3' + b'\x00' * 16)
    (reading / 'image.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00' * 16)

    handout_lesson = course / '02@advanced' / '01@handout'
    handout = handout_lesson / '01@handout'
    handout.mkdir(parents=True)
    (handout / 'handout.pdf').write_bytes(b'%PDF-1.4\n')
    return course
