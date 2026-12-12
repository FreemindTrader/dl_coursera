from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from app.models import Course, Lesson
from app.services import importer

ARCHIVE = Path(r'C:\Coursera\Archive\ibm-rag-and-agentic-ai')
MEDIA = Path(r'C:\Coursera\Jellyfin')


@unittest.skipUnless(ARCHIVE.is_dir(), 'real certificate archive is not available')
class RealArchiveImportTests(unittest.TestCase):
    """Acceptance-level import of a real downloaded Professional Certificate."""

    @classmethod
    def setUpClass(cls):
        support.reset_database()
        with support.session() as session:
            cls.stats = importer.import_library(session, ARCHIVE, media_root=MEDIA)
        with support.session() as session:
            cls.courses = session.query(Course).order_by(Course.position).all()
            cls.lesson_types = {
                row[0] for row in session.query(Lesson.lesson_type).distinct()
            }

    def test_ten_courses_imported_in_certificate_order(self):
        self.assertEqual(len(self.courses), 10)
        self.assertEqual(self.courses[0].title, 'Develop Generative AI Applications: Get Started')
        self.assertEqual(self.courses[-1].title, 'RAG and Agentic AI Capstone Project')
        self.assertEqual(
            [course.position for course in self.courses], list(range(1, 11))
        )

    def test_lessons_and_types_match_the_archive(self):
        crawl = json.loads((ARCHIVE / '.cache' / 'crawl.json').read_text(encoding='utf-8'))
        online_items = 0
        withheld_items = 0
        for course in crawl.get('courses') or []:
            online_items += sum(
                len(lesson.get('items') or [])
                for module in course.get('modules') or []
                for lesson in module.get('lessons') or []
            )
            withheld_items += len(course.get('skippedItems') or [])
        with support.session() as session:
            total = session.query(Lesson).count()
            unavailable = session.query(Lesson).filter(Lesson.available.is_(False)).count()
            videos = session.query(Lesson).filter(Lesson.lesson_type == 'video').count()
            readings = session.query(Lesson).filter(Lesson.lesson_type == 'reading').count()
        self.assertEqual(total, online_items + withheld_items)
        self.assertEqual(unavailable, withheld_items)
        self.assertEqual(videos, 110)
        self.assertEqual(readings, 110)
        self.assertLessEqual(self.lesson_types, {'video', 'reading', 'unavailable'})

    def test_collection_metadata_is_real(self):
        for course in self.courses:
            self.assertEqual(course.collection_title, 'IBM RAG and Agentic AI')
            self.assertEqual(course.collection_slug, 'ibm-rag-and-agentic-ai')
            self.assertTrue(course.description)

    def test_artwork_comes_from_exported_jellyfin_library(self):
        without_artwork = [course.title for course in self.courses if not course.artwork_path]
        self.assertEqual(without_artwork, [])
        for course in self.courses:
            self.assertTrue(os.path.isfile(course.artwork_path))

    def test_subtitles_are_available_for_every_video(self):
        with support.session() as session:
            videos = session.query(Lesson).filter(Lesson.lesson_type == 'video').all()
            missing = [
                lesson.title
                for lesson in videos
                if not any(resource.kind == 'subtitle' for resource in lesson.resources)
            ]
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
