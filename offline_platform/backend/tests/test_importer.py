from __future__ import annotations

import json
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


class OutlineParityTests(unittest.TestCase):
    """Skipped Coursera items and lesson grouping must survive import and rescan."""

    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='library-parity-'))
        cls.course = cls.root / 'demo-course'
        (cls.course / '.cache').mkdir(parents=True)
        cls._write_crawl(1)
        cls._make_items()
        with support.session() as session:
            importer.import_library(session, cls.root)
        with support.session() as session:
            cls.course_id = session.query(Course).one().id

    @classmethod
    def _write_crawl(cls, skipped_position: int) -> None:
        crawl = {
            'type': 'Course',
            'id': 'course-parity',
            'name': 'Parity Course',
            'slug': 'demo-course',
            'modules': [
                {
                    'id': 'module-1',
                    'name': 'Module One',
                    'slug': 'module-one',
                    'lessons': [
                        {
                            'id': 'lesson-1',
                            'name': 'Group A',
                            'slug': 'group-a',
                            'items': [
                                {'type': 'Lecture', 'id': 'v1', 'name': 'Video A', 'slug': 'video-a'},
                                {'type': 'Quiz', 'id': 'q1', 'name': 'Quiz A', 'slug': 'quiz-a'},
                                {
                                    'type': 'Supplement',
                                    'id': 'r1',
                                    'name': 'Reading A',
                                    'slug': 'reading-a',
                                },
                            ],
                        }
                    ],
                }
            ],
            'skippedItems': [
                {
                    'id': 'locked-1',
                    'type': 'ungradedLab',
                    'title': 'Locked Lab',
                    'slug': 'locked-lab',
                    'reason': 'item type is not supported by the downloader',
                    'locked': True,
                    'module_id': 'module-1',
                    'lesson_id': 'lesson-1',
                    'module_index': 0,
                    'lesson_index': 0,
                    'position': skipped_position,
                }
            ],
        }
        (cls.course / '.cache' / 'crawl.json').write_text(
            json.dumps(crawl), encoding='utf-8'
        )

    @classmethod
    def _make_items(cls) -> None:
        lesson = cls.course / '01@module-one' / '01@group-a'
        video = lesson / '01@video-a'
        video.mkdir(parents=True)
        (video / '01@.mp4').write_bytes(b'\x00' * 32)
        quiz = lesson / '02@quiz-a'
        quiz.mkdir(parents=True)
        (quiz / '01@quiz-a.html').write_text('<html><body>Quiz</body></html>', encoding='utf-8')
        reading = lesson / '03@reading-a'
        reading.mkdir(parents=True)
        (reading / '01@reading-a.html').write_text(
            '<html><body>Reading</body></html>', encoding='utf-8'
        )

    def setUp(self):
        self._write_crawl(1)
        with support.session() as session:
            importer.import_library(session, self.root)

    def test_skipped_item_is_inserted_in_online_order(self):
        with support.session() as session:
            course = session.get(Course, self.course_id)
            lessons = course.modules[0].lessons
            self.assertEqual(
                [lesson.title for lesson in lessons],
                ['Video A', 'Locked Lab', 'Quiz A', 'Reading A'],
            )
            locked = lessons[1]
            self.assertFalse(locked.available)
            self.assertEqual(locked.lesson_type, 'unavailable')
            self.assertEqual(locked.resources, [])
            self.assertEqual(lessons[0].group_title, 'Group A')
            self.assertEqual(lessons[2].group_title, 'Group A')

    def test_quiz_page_keeps_its_declared_type(self):
        with support.session() as session:
            quiz = session.query(Lesson).filter(Lesson.title == 'Quiz A').one()
            self.assertEqual(quiz.lesson_type, 'quiz')
            self.assertTrue(quiz.available)
            self.assertEqual([resource.kind for resource in quiz.resources], ['reading'])

    def test_rescan_keeps_progress_when_positions_shift(self):
        with support.session() as session:
            video = session.query(Lesson).filter(Lesson.title == 'Video A').one()
            video_id = video.id
            session.add(
                LessonProgress(lesson_id=video_id, completed=True, position_seconds=12.5)
            )
            session.commit()

        self._write_crawl(0)
        with support.session() as session:
            importer.import_library(session, self.root)

        with support.session() as session:
            lessons = session.get(Course, self.course_id).modules[0].lessons
            self.assertEqual(
                [lesson.title for lesson in lessons],
                ['Locked Lab', 'Video A', 'Quiz A', 'Reading A'],
            )
            video = session.query(Lesson).filter(Lesson.title == 'Video A').one()
            self.assertEqual(video.id, video_id)
            progress = session.query(LessonProgress).filter_by(lesson_id=video_id).one()
            self.assertTrue(progress.completed)
            self.assertAlmostEqual(progress.position_seconds, 12.5)


class WithheldOutlineTests(unittest.TestCase):
    """Modules and lessons Coursera withheld entirely must still appear in the outline."""

    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='library-withheld-'))
        cls.course = cls.root / 'offline-course'
        (cls.course / '.cache').mkdir(parents=True)
        (cls.course / '01@module-one' / '01@group-a' / '01@video-a').mkdir(parents=True)
        (cls.course / '01@module-one' / '01@group-a' / '01@video-a' / '01@.mp4').write_bytes(
            b'\x00' * 32
        )
        cls._write_crawl(with_module_two=True)
        with support.session() as session:
            importer.import_library(session, cls.root)
        with support.session() as session:
            cls.course_id = session.query(Course).one().id

    @classmethod
    def _write_crawl(cls, *, with_module_two: bool) -> None:
        skipped = [
            {
                'id': 'locked-in-one',
                'type': 'ungradedAssignment',
                'title': 'Locked Quiz',
                'slug': 'locked-quiz',
                'module_id': 'module-1',
                'lesson_id': 'lesson-1',
                'module_index': 0,
                'lesson_index': 0,
                'position': 1,
            }
        ]
        if with_module_two:
            skipped.append(
                {
                    'id': 'locked-module-two',
                    'type': 'peer',
                    'title': 'Locked Peer Review',
                    'slug': 'locked-peer-review',
                    'module_id': 'module-2',
                    'module_title': 'Module Two',
                    'lesson_id': 'lesson-2',
                    'lesson_title': 'Group B',
                    'module_index': 1,
                    'lesson_index': 0,
                    'position': 0,
                }
            )
        crawl = {
            'type': 'Course',
            'id': 'course-withheld',
            'name': 'Withheld Course',
            'slug': 'offline-course',
            'modules': [
                {
                    'id': 'module-1',
                    'name': 'Module One',
                    'slug': 'module-one',
                    'lessons': [
                        {
                            'id': 'lesson-1',
                            'name': 'Group A',
                            'slug': 'group-a',
                            'items': [
                                {'type': 'Lecture', 'id': 'v1', 'name': 'Video A', 'slug': 'video-a'}
                            ],
                        }
                    ],
                }
            ],
            'skippedItems': skipped,
        }
        (cls.course / '.cache' / 'crawl.json').write_text(
            json.dumps(crawl), encoding='utf-8'
        )

    def setUp(self):
        self._write_crawl(with_module_two=True)
        with support.session() as session:
            importer.import_library(session, self.root)

    def test_withheld_module_is_reconstructed_from_outline_metadata(self):
        with support.session() as session:
            course = session.get(Course, self.course_id)
            self.assertEqual(
                [module.title for module in course.modules], ['Module One', 'Module Two']
            )
            first = course.modules[0].lessons
            self.assertEqual([lesson.title for lesson in first], ['Video A', 'Locked Quiz'])
            self.assertEqual([lesson.available for lesson in first], [True, False])
            second = course.modules[1].lessons
            self.assertEqual([lesson.title for lesson in second], ['Locked Peer Review'])
            self.assertEqual(second[0].group_title, 'Group B')
            self.assertFalse(second[0].available)

    def test_rescan_drops_outline_entries_that_disappear(self):
        self._write_crawl(with_module_two=False)
        with support.session() as session:
            importer.import_library(session, self.root)
        with support.session() as session:
            course = session.get(Course, self.course_id)
            self.assertEqual([module.title for module in course.modules], ['Module One'])
            self.assertEqual(
                [lesson.title for lesson in course.modules[0].lessons],
                ['Video A', 'Locked Quiz'],
            )
            self.assertEqual(
                session.query(Lesson).filter(Lesson.title == 'Locked Peer Review').count(), 0
            )


if __name__ == '__main__':
    unittest.main()
