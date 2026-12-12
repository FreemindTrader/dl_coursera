from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from app.models import Course, Lesson, LessonProgress
from app.services import importer
from app.services.manifest import read_manifest
from tests.fixtures import make_course


class ImporterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='library-test-'))
        make_course(cls.root)
        with support.session() as session:
            cls.stats = importer.import_library(session, cls.root)
        cls.course_id = None
        with support.session() as session:
            cls.course_id = session.query(Course).one().id

    def test_course_summary_uses_crawl_metadata(self):
        with support.session() as session:
            course = session.get(Course, self.course_id)
            self.assertEqual(course.title, 'Demo Course')
            self.assertEqual(course.description, 'A synthetic course used by importer tests.')
            self.assertEqual(course.kind, 'course')
            self.assertEqual(len(course.modules), 2)

    def test_items_become_ordered_lessons(self):
        with support.session() as session:
            course = session.get(Course, self.course_id)
            lessons = [lesson for module in course.modules for lesson in module.lessons]
            self.assertEqual([lesson.title for lesson in lessons], [
                'Intro Video',
                'Reading One',
                'Practice Quiz',
                'Handout',
            ])
            self.assertEqual([lesson.lesson_type for lesson in lessons], [
                'video',
                'reading',
                'quiz',
                'attachment',
            ])
            for module in course.modules:
                positions = [lesson.position for lesson in module.lessons]
                self.assertEqual(positions, sorted(positions))

    def test_missing_quiz_is_kept_and_marked_unavailable(self):
        with support.session() as session:
            quiz = session.query(Lesson).filter(Lesson.title == 'Practice Quiz').one()
            self.assertEqual(quiz.lesson_type, 'quiz')
            self.assertFalse(quiz.available)
            self.assertEqual(quiz.resources, [])

    def test_resources_are_classified(self):
        with support.session() as session:
            video = session.query(Lesson).filter(Lesson.title == 'Intro Video').one()
            kinds = sorted(resource.kind for resource in video.resources)
            self.assertEqual(kinds, ['subtitle', 'video'])
            subtitle = next(r for r in video.resources if r.kind == 'subtitle')
            self.assertEqual(subtitle.language, 'en')

            reading = session.query(Lesson).filter(Lesson.title == 'Reading One').one()
            self.assertEqual(
                sorted(resource.kind for resource in reading.resources),
                ['audio', 'reading'],
            )

    def test_manifest_uses_relative_paths(self):
        manifest_file = importer.manifest_path(self.course_id)
        self.assertTrue(manifest_file.is_file())
        payload = manifest_file.read_text(encoding='utf-8')
        self.assertNotIn(str(self.root), payload)
        manifest = read_manifest(manifest_file)
        first = manifest.modules[0].lessons[0].resources[0]
        self.assertFalse(first.path.startswith('C:'))

    def test_second_import_is_idempotent_and_preserves_progress(self):
        with support.session() as session:
            lesson = session.query(Lesson).filter(Lesson.title == 'Intro Video').one()
            lesson_id = lesson.id
            session.add(
                LessonProgress(lesson_id=lesson_id, completed=True, position_seconds=42.5)
            )
            session.commit()

        with support.session() as session:
            stats = importer.import_library(session, self.root)

        with support.session() as session:
            self.assertEqual(stats.courses, 1)
            self.assertEqual(session.query(Course).count(), 1)
            lesson = session.query(Lesson).filter(Lesson.title == 'Intro Video').one()
            self.assertEqual(lesson.id, lesson_id)
            progress = session.query(LessonProgress).filter_by(lesson_id=lesson_id).one()
            self.assertTrue(progress.completed)
            self.assertAlmostEqual(progress.position_seconds, 42.5)

    def test_missing_library_root_reports_error(self):
        with support.session() as session:
            stats = importer.import_library(session, self.root / 'does-not-exist')
            self.assertTrue(any('not found' in error for error in stats.errors))


if __name__ == '__main__':
    unittest.main()
