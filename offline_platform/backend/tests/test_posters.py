from __future__ import annotations

import unittest
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from app import config
from app.main import app


def fake_response(content: bytes) -> mock.Mock:
    return mock.Mock(
        status_code=200,
        headers={'content-type': 'image/jpeg'},
        content=content,
    )


class PosterEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def setUp(self):
        from app.api import routes_coursera

        routes_coursera._poster_failures.clear()

    def test_downloads_once_then_serves_from_disk(self):
        from app.api import routes_coursera

        payload = b'fake-jpeg-bytes'
        with mock.patch.object(
            routes_coursera.service,
            'fetch_photo_url',
            return_value='https://images.coursera.org/demo.jpg',
        ), mock.patch.object(
            routes_coursera.httpx, 'get', return_value=fake_response(payload)
        ) as get:
            response = self.client.get('/api/coursera/poster/demo-course')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, payload)
        self.assertIn('max-age', response.headers.get('cache-control', ''))
        get.assert_called_once()
        cached = config.DATA_DIR / 'posters' / 'demo-course.jpg'
        self.assertTrue(cached.is_file())

        # The cached file answers later requests without touching Coursera again.
        with mock.patch.object(
            routes_coursera.service, 'fetch_photo_url'
        ) as photo, mock.patch.object(routes_coursera.httpx, 'get') as get2:
            response = self.client.get('/api/coursera/poster/demo-course')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, payload)
        photo.assert_not_called()
        get2.assert_not_called()

    def test_download_failure_is_404_and_negative_cached(self):
        from app.api import routes_coursera

        with mock.patch.object(
            routes_coursera.service,
            'fetch_photo_url',
            return_value='https://images.coursera.org/broken.jpg',
        ), mock.patch.object(
            routes_coursera.httpx,
            'get',
            side_effect=ConnectionError('coursera unreachable'),
        ) as get:
            response = self.client.get('/api/coursera/poster/broken-course')
        self.assertEqual(response.status_code, 404)
        get.assert_called_once()

        # Within the negative TTL the failure is remembered: no second network call.
        with mock.patch.object(
            routes_coursera.service, 'fetch_photo_url'
        ) as photo, mock.patch.object(routes_coursera.httpx, 'get') as get2:
            response = self.client.get('/api/coursera/poster/broken-course')
        self.assertEqual(response.status_code, 404)
        photo.assert_not_called()
        get2.assert_not_called()

    def test_missing_cover_returns_404(self):
        from app.api import routes_coursera

        with mock.patch.object(
            routes_coursera.service, 'fetch_photo_url', return_value=None
        ):
            response = self.client.get('/api/coursera/poster/no-cover')
        self.assertEqual(response.status_code, 404)

    def test_invalid_type_is_400(self):
        self.assertEqual(
            self.client.get('/api/coursera/poster/demo?type=nope').status_code, 400
        )

    def test_invalid_slug_is_404(self):
        self.assertEqual(
            self.client.get('/api/coursera/poster/Bad Slug').status_code, 404
        )


if __name__ == '__main__':
    unittest.main()
