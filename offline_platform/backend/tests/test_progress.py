from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app
from app.models import Course, Lesson
from tests.fixtures import make_course


class ProgressApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='progress-test-'))
        make_course(cls.root)
        support.set_setting(library_root=str(cls.root), media_root=str(cls.root))
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.client.post('/api/library/import', json={'path': str(cls.root)})
        with support.session() as session:
            cls.course_id = session.query(Course).one().id
            cls.lesson_id = session.query(Lesson).filter(Lesson.title == 'Intro Video').one().id

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_position_is_persisted(self):
        response = self.client.put(
            '/api/progress/lessons/%s' % self.lesson_id,
            json={'position_seconds': 12.5},
        )
        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(response.json()['position_seconds'], 12.5)
        stored = self.client.get('/api/progress/lessons/%s' % self.lesson_id).json()
        self.assertAlmostEqual(stored['position_seconds'], 12.5)

    def test_completion_updates_course_progress_and_resume_lesson(self):
        response = self.client.put(
            '/api/progress/lessons/%s' % self.lesson_id,
            json={'completed': True, 'position_seconds': 30},
        )
        self.assertTrue(response.json()['completed'])

        body = self.client.get('/api/progress/courses/%s' % self.course_id).json()
        self.assertEqual(body['completed_count'], 1)
        self.assertEqual(body['lesson_count'], 4)
        self.assertEqual(body['progress_percent'], 25.0)
        self.assertEqual(body['last_lesson_id'], self.lesson_id)

        detail = self.client.get('/api/library/courses/%s' % self.course_id).json()
        self.assertEqual(detail['last_lesson_id'], self.lesson_id)
        self.assertEqual(detail['completed_count'], 1)

    def test_opening_a_lesson_records_last_accessed(self):
        with support.session() as session:
            other = session.query(Lesson).filter(Lesson.title == 'Reading One').one().id
        self.client.put('/api/progress/lessons/%s' % other, json={})
        body = self.client.get('/api/progress/courses/%s' % self.course_id).json()
        self.assertEqual(body['last_lesson_id'], other)

    def test_negative_position_is_rejected(self):
        response = self.client.put(
            '/api/progress/lessons/%s' % self.lesson_id,
            json={'position_seconds': -5},
        )
        self.assertEqual(response.status_code, 422)

    def test_unknown_lesson_is_404(self):
        self.assertEqual(self.client.get('/api/progress/lessons/99999').status_code, 404)
        self.assertEqual(
            self.client.put('/api/progress/lessons/99999', json={'completed': True}).status_code,
            404,
        )


if __name__ == '__main__':
    unittest.main()
