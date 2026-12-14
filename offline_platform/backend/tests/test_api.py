from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app
from tests.fixtures import make_course


class LibraryApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='library-api-test-'))
        make_course(cls.root)
        support.set_setting(library_root=str(cls.root), media_root=str(cls.root))
        cls.client = TestClient(app)
        cls.client.__enter__()
        response = cls.client.post('/api/library/import', json={'path': str(cls.root)})
        cls.import_body = response.json()
        cls.import_status = response.status_code
        courses = cls.client.get('/api/library/courses').json()['courses']
        cls.course_id = courses[0]['id']
        detail = cls.client.get('/api/library/courses/%s' % cls.course_id).json()
        cls.lesson_id = detail['modules'][0]['lessons'][0]['id']

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_import_reports_counts(self):
        self.assertEqual(self.import_status, 200, self.import_body)
        self.assertEqual(self.import_body['courses'], 1)
        self.assertEqual(self.import_body['lessons'], 4)
        self.assertGreaterEqual(self.import_body['resources'], 4)

    def test_course_list_includes_progress_fields(self):
        body = self.client.get('/api/library/courses').json()
        self.assertEqual(body['total'], 1)
        course = body['courses'][0]
        self.assertEqual(course['title'], 'Demo Course')
        self.assertEqual(course['lesson_count'], 4)
        self.assertEqual(course['progress_percent'], 0.0)

    def test_course_detail_has_modules_and_lessons(self):
        body = self.client.get('/api/library/courses/%s' % self.course_id).json()
        self.assertEqual(len(body['modules']), 2)
        self.assertEqual(body['modules'][0]['title'], 'Getting Started')
        self.assertEqual(len(body['modules'][0]['lessons']), 3)

    def test_lesson_resources_and_types(self):
        body = self.client.get('/api/library/lessons/%s' % self.lesson_id).json()
        self.assertEqual(body['lesson_type'], 'video')
        self.assertTrue(body['has_subtitles'])
        self.assertEqual(sorted(item['kind'] for item in body['resources']), ['subtitle', 'video'])

    def test_video_resource_supports_http_range_resume(self):
        """Android clients resume downloads via Range/206 — must work against this API."""
        resources = self.client.get(
            '/api/library/lessons/%s/resources' % self.lesson_id
        ).json()
        video = next(item for item in resources if item['kind'] == 'video')
        response = self.client.get(
            '/api/library/resources/%s/file' % video['id'],
            headers={'Range': 'bytes=0-9'},
        )
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.headers.get('accept-ranges'), 'bytes')
        self.assertTrue(response.headers.get('content-range', '').startswith('bytes 0-9/'))
        self.assertTrue(response.headers.get('last-modified'))
        self.assertEqual(len(response.content), 10)

    def test_search_matches_titles(self):
        body = self.client.get('/api/library/search', params={'q': 'Reading'}).json()
        self.assertEqual(body['query'], 'Reading')
        self.assertEqual(len(body['lessons']), 1)
        self.assertEqual(body['lessons'][0]['title'], 'Reading One')

    def test_manifest_endpoint_returns_schema(self):
        response = self.client.get('/api/library/courses/%s/manifest' % self.course_id)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['schema_version'], 1)
        self.assertEqual(payload['course']['slug'], 'demo-course')

    def test_unknown_course_is_404(self):
        self.assertEqual(self.client.get('/api/library/courses/9999').status_code, 404)

    def test_import_outside_library_root_is_forbidden(self):
        response = self.client.post('/api/library/import', json={'path': str(self.root.parent)})
        self.assertEqual(response.status_code, 403)

    def test_import_missing_path_is_rejected(self):
        response = self.client.post(
            '/api/library/import', json={'path': str(self.root / 'missing')}
        )
        self.assertEqual(response.status_code, 400)


if __name__ == '__main__':
    unittest.main()
