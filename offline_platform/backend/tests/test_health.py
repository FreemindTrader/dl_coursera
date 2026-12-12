from __future__ import annotations

import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp(prefix='offline-platform-test-')
os.environ.setdefault('OFFLINE_PLATFORM_DATA', _TMP)
os.environ.setdefault('OFFLINE_PLATFORM_DB', 'sqlite:///%s/platform.db' % _TMP)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


class HealthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_health_reports_database_and_version(self):
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['status'], 'ok')
        self.assertTrue(body['database'])
        self.assertTrue(body['version'])
        self.assertIn('library_root', body)

    def test_unknown_api_path_returns_json_404(self):
        response = self.client.get('/api/does-not-exist')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['detail'], 'Not Found')

    def test_frontend_not_built_is_reported(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Frontend build not found', response.json()['detail'])


if __name__ == '__main__':
    unittest.main()
