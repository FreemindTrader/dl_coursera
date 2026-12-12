from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app


class SettingsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='settings-library-'))
        cls.cookies = Path(tempfile.mkdtemp(prefix='settings-cookies-')) / 'cookies.txt'
        cls.cookies.write_text('secret-cookie-value', encoding='utf-8')
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_settings_hide_cookie_contents(self):
        response = self.client.put(
            '/api/settings',
            json={'cookies_path': str(self.cookies), 'subtitle_languages': 'en,es'},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['cookies_exists'])
        self.assertNotIn('secret-cookie-value', response.text)
        self.assertEqual(body['subtitle_languages'], 'en,es')

    def test_settings_roundtrip(self):
        updated = self.client.put(
            '/api/settings', json={'library_root': str(self.library)}
        ).json()
        self.assertEqual(updated['library_root'], str(self.library))
        fetched = self.client.get('/api/settings').json()
        self.assertEqual(fetched['library_root'], str(self.library))

    def test_unknown_setting_is_ignored(self):
        response = self.client.put('/api/settings', json={'unknown_key': 'x'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('unknown_key', response.text)


if __name__ == '__main__':
    unittest.main()
