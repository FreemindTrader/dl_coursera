from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app
from app.models import Course, Lesson, Resource
from tests.fixtures import make_course


class MediaApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.root = Path(tempfile.mkdtemp(prefix='media-api-test-'))
        make_course(cls.root)
        support.set_setting(library_root=str(cls.root), media_root=str(cls.root))
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.client.post('/api/library/import', json={'path': str(cls.root)})
        with support.session() as session:
            cls.course_id = session.query(Course).one().id
            cls.video = session.query(Lesson).filter(Lesson.lesson_type == 'video').one()
            cls.video_resource = next(r for r in cls.video.resources if r.kind == 'video')
            cls.reading = session.query(Lesson).filter(Lesson.title == 'Reading One').one()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_media_supports_range_requests(self):
        response = self.client.get(
            '/api/library/resources/%s/file' % self.video_resource.id,
            headers={'Range': 'bytes=0-3'},
        )
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.headers['content-range'], 'bytes 0-3/32')
        self.assertEqual(len(response.content), 4)

    def test_subtitles_are_converted_to_webvtt(self):
        response = self.client.get('/api/library/lessons/%s/subtitles' % self.video.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'].split(';')[0], 'text/vtt')
        self.assertTrue(response.text.startswith('WEBVTT'))
        self.assertIn('00:00:00.000 --> 00:00:01.000', response.text)

    def test_reading_is_sanitized_and_rewritten(self):
        response = self.client.get('/api/library/lessons/%s/reading' % self.reading.id)
        self.assertEqual(response.status_code, 200)
        body = response.text
        self.assertNotIn('<script', body)
        self.assertNotIn('example.com/tracker.js', body)
        self.assertIn('data-remote="blocked"', body)
        self.assertIn('/api/library/courses/%s/asset/' % self.course_id, body)
        self.assertIn('notes.css', body)
        self.assertIn("default-src 'none'", response.headers['content-security-policy'])

    def test_reading_asset_is_served(self):
        response = self.client.get('/api/library/lessons/%s/reading' % self.reading.id)
        asset_url = response.text.split('src="')[1].split('"')[0]
        asset = self.client.get(asset_url)
        self.assertEqual(asset.status_code, 200)
        self.assertEqual(asset.headers['content-type'], 'image/png')

    def test_transcript_is_plain_text(self):
        response = self.client.get('/api/library/lessons/%s/transcript' % self.reading.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'].split(';')[0], 'text/plain')
        self.assertIn('Hello reader', response.text)
        self.assertNotIn('<h1>', response.text)

    def test_asset_traversal_is_rejected(self):
        from app.security import UnsafePath, resolve_relative

        with self.assertRaises(UnsafePath):
            resolve_relative(self.root / 'demo-course', '../../secret.txt')
        response = self.client.get(
            f'/api/library/courses/{self.course_id}/asset/..%2F..%2Fsecret.txt'
        )
        self.assertIn(response.status_code, (404, 422))

    def test_artwork_is_served_from_an_allowed_root(self):
        with support.session() as session:
            course = session.get(Course, self.course_id)
            course.artwork_path = str(self.root / 'demo-course' / '01@getting-started' / '01@welcome' / '02@reading-one' / 'image.png')
            session.commit()
        response = self.client.get('/api/artwork/%s' % self.course_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'], 'image/png')

    def test_artwork_outside_library_roots_is_refused(self):
        outside = Path(tempfile.mkdtemp(prefix='outside-art-')) / 'poster.png'
        outside.write_bytes(b'\x89PNG\r\n\x1a\n')
        with support.session() as session:
            course = session.get(Course, self.course_id)
            course.artwork_path = str(outside)
            session.commit()
        response = self.client.get('/api/artwork/%s' % self.course_id)
        self.assertEqual(response.status_code, 403)


if __name__ == '__main__':
    unittest.main()
