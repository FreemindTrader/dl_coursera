from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app import config
from app.main import app, create_app


class HealthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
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

    def test_missing_frontend_build_is_reported(self):
        empty = Path(tempfile.mkdtemp(prefix='no-frontend-')) / 'dist'
        with mock.patch.object(config, 'FRONTEND_DIST', empty):
            isolated = create_app()
            with TestClient(isolated) as client:
                response = client.get('/')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Frontend build not found', response.json()['detail'])

    @unittest.skipUnless(
        (config.FRONTEND_DIST / 'index.html').is_file(), 'frontend build not present'
    )
    def test_built_frontend_is_served(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('<div id="root">', response.text)


if __name__ == '__main__':
    unittest.main()
