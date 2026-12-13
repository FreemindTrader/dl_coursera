from __future__ import annotations

import json
import tempfile
import unittest
from http.cookiejar import MozillaCookieJar
from pathlib import Path
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app
from app.models import Course
from app.services import auth_manager, coursera_api


def cookie(name: str, value: str = 'token') -> dict:
    return {
        'name': name,
        'value': value,
        'domain': '.coursera.org',
        'path': '/',
        'secure': True,
        'expires': 1900000000,
        'httpOnly': True,
    }


class NetscapeCookieTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='auth-cookies-'))
        self.path = self.dir / 'cookies.txt'

    def test_written_file_loads_with_cookiejar(self):
        auth_manager.write_netscape_cookies(str(self.path), [cookie('CAUTH', 'v1'), cookie('CSRF3-Token', 'v2')])
        jar = MozillaCookieJar(str(self.path))
        jar.load(ignore_discard=True, ignore_expires=True)
        names = {c.name for c in jar}
        self.assertIn('CAUTH', names)
        self.assertIn('CSRF3-Token', names)

    def test_parsed_back_by_coursera_api(self):
        auth_manager.write_netscape_cookies(str(self.path), [cookie('CAUTH', 'v1')])
        cookies = coursera_api.parse_cookie_text(self.path.read_text(encoding='utf-8'))
        self.assertEqual(cookies['CAUTH'], 'v1')

    def test_values_never_appear_in_metadata(self):
        data_dir = Path(tempfile.mkdtemp(prefix='auth-data-'))
        auth_manager._write_metadata(data_dir, str(self.path), 'user-123', [cookie('CAUTH', 'v1')])
        text = (data_dir / 'auth' / 'session.json').read_text(encoding='utf-8')
        self.assertNotIn('v1', text)
        metadata = auth_manager.read_metadata(data_dir)
        self.assertEqual(metadata['user_id'], 'user-123')
        self.assertEqual(metadata['method'], 'interactive-login')
        self.assertEqual(metadata['expires_at'], 1900000000)


class SessionStorageTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = Path(tempfile.mkdtemp(prefix='auth-store-'))
        self.path = self.data_dir / 'cookies.txt'
        auth_manager.clear_status_cache()

    def test_status_without_cookies_file(self):
        settings = {'cookies_path': str(self.path)}
        status = auth_manager.stored_session_status(settings, self.data_dir, validate=False)
        self.assertFalse(status['cookies_exists'])
        self.assertIn('Log in', status['error'])

    def test_status_validates_via_coursera_api(self):
        self.path.write_text('CAUTH=x', encoding='utf-8')
        settings = {'cookies_path': str(self.path)}
        with mock.patch.object(coursera_api, 'check_session', return_value={'authenticated': True, 'user_id': 'u1'}):
            status = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertTrue(status['authenticated'])
        self.assertEqual(status['user_id'], 'u1')
        # cached second call does not re-check
        with mock.patch.object(coursera_api, 'check_session', side_effect=AssertionError('should be cached')):
            status = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertTrue(status['authenticated'])

    def test_status_reports_expired_session(self):
        self.path.write_text('CAUTH=x', encoding='utf-8')
        settings = {'cookies_path': str(self.path)}
        with mock.patch.object(
            coursera_api, 'check_session',
            side_effect=coursera_api.CourseraAuthError('session cookie is invalid or expired'),
        ):
            status = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertFalse(status['authenticated'])
        self.assertIn('expired', status['error'])

    def test_cache_invalidated_when_cookie_file_changes(self):
        # Regression: a successful re-login must invalidate the cached "expired" verdict.
        self.path.write_text('CAUTH=old', encoding='utf-8')
        settings = {'cookies_path': str(self.path)}
        with mock.patch.object(
            coursera_api, 'check_session',
            side_effect=coursera_api.CourseraAuthError('session cookie is invalid or expired'),
        ):
            stale = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertFalse(stale['authenticated'])

        # A new login writes a fresh cookie file (different mtime) and primes the cache.
        auth_manager.write_netscape_cookies(str(self.path), [cookie('CAUTH', 'new')])
        auth_manager._prime_status_cache(str(self.path), 'u-new')
        fresh = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertTrue(fresh['authenticated'])
        self.assertEqual(fresh['user_id'], 'u-new')

    def test_writing_cookies_clears_cache_even_without_priming(self):
        self.path.write_text('CAUTH=old', encoding='utf-8')
        settings = {'cookies_path': str(self.path)}
        with mock.patch.object(
            coursera_api, 'check_session',
            side_effect=coursera_api.CourseraAuthError('session cookie is invalid or expired'),
        ):
            auth_manager.stored_session_status(settings, self.data_dir, validate=True)

        auth_manager.write_netscape_cookies(str(self.path), [cookie('CAUTH', 'new')])
        with mock.patch.object(
            coursera_api, 'check_session', return_value={'authenticated': True, 'user_id': 'u2'},
        ) as checker:
            fresh = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        self.assertTrue(fresh['authenticated'])
        checker.assert_called_once()  # the stale verdict was not reused

    def test_sync_skipped_when_profile_missing(self):
        self.assertFalse(auth_manager.sync_session_from_profile(self.data_dir, str(self.path)))

    def test_status_syncs_profile_before_validating(self):
        self.path.write_text('CAUTH=x', encoding='utf-8')
        settings = {'cookies_path': str(self.path)}
        with mock.patch.object(
            auth_manager, 'sync_session_from_profile', return_value=False,
        ) as sync_mock, mock.patch.object(
            coursera_api, 'check_session', return_value={'authenticated': True, 'user_id': 'u1'},
        ):
            status = auth_manager.stored_session_status(settings, self.data_dir, validate=True)
        sync_mock.assert_called_once_with(self.data_dir, str(self.path))
        self.assertTrue(status['authenticated'])

    def test_validate_for_download_raises_when_not_authenticated(self):
        settings = {'cookies_path': str(self.path)}
        with self.assertRaises(coursera_api.CourseraAuthError):
            auth_manager.validate_for_download(settings, self.data_dir)

    def test_logout_removes_all_auth_material(self):
        self.path.write_text('CAUTH=x', encoding='utf-8')
        profile = auth_manager.browser_profile_dir(self.data_dir)
        profile.mkdir(parents=True)
        (profile / 'marker.txt').write_text('x', encoding='utf-8')
        auth_manager._write_metadata(self.data_dir, str(self.path), 'u1', [cookie('CAUTH')])
        auth_manager.delete_session(self.data_dir, str(self.path))
        self.assertFalse(self.path.exists())
        self.assertFalse(auth_manager.session_metadata_path(self.data_dir).exists())
        self.assertFalse(profile.exists())


class AuthRoutesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.data_dir = Path(tempfile.mkdtemp(prefix='auth-routes-'))
        cls.cookies = Path(tempfile.mkdtemp(prefix='auth-routes-cookies-')) / 'cookies.txt'
        support.set_setting(library_root=str(cls.data_dir), media_root=str(cls.data_dir))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def setUp(self):
        # Reset module-level login state and status cache between tests.
        with auth_manager._lock:
            auth_manager._login.update({
                'phase': 'idle', 'error': None, 'started_at': None,
                'finished_at': None, 'cancel_requested': False,
            })
            auth_manager._status_cache.update({'validated_at': 0.0, 'status': None})
        auth_manager.delete_session(self.data_dir, str(self.cookies))
        # Point the configured cookies path at the per-test temp file.
        import app.config as config

        self._orig_data = config.DATA_DIR
        config.DATA_DIR = self.data_dir
        support.set_setting_extra = None

    def tearDown(self):
        import app.config as config

        config.DATA_DIR = self._orig_data

    def _set_cookies_path(self):
        response = self.client.put('/api/settings', json={'cookies_path': str(self.cookies)})
        self.assertEqual(response.status_code, 200)

    def test_login_starts_and_reports_phase(self):
        self._set_cookies_path()
        with mock.patch.object(auth_manager, '_run_login', lambda *a: None):
            response = self.client.post('/api/auth/login')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['login_in_progress'])
        auth_manager.cancel_login()

    def test_second_login_conflicts(self):
        self._set_cookies_path()
        with mock.patch.object(auth_manager, '_run_login', lambda *a: None):
            self.client.post('/api/auth/login')
            response = self.client.post('/api/auth/login')
        self.assertEqual(response.status_code, 409)
        auth_manager.cancel_login()

    def test_logout_clears_session(self):
        self._set_cookies_path()
        self.cookies.write_text('CAUTH=x', encoding='utf-8')
        response = self.client.post('/api/auth/logout')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body['cookies_exists'])
        self.assertFalse(self.cookies.exists())

    def test_status_reflects_validation(self):
        self._set_cookies_path()
        self.cookies.write_text('CAUTH=x', encoding='utf-8')
        with mock.patch.object(coursera_api, 'check_session', return_value={'authenticated': True, 'user_id': 'u9'}):
            response = self.client.get('/api/auth/status')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['authenticated'])
        self.assertEqual(body['user_id'], 'u9')
        # cookie value must never be echoed
        self.assertNotIn('CAUTH=x', response.text)


class ProgramsEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='programs-library-'))
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_programs_group_by_collection_metadata(self):
        with support.session() as db:
            db.add(Course(slug='dl-course-1', title='Course One', description='', kind='course',
                          local_dir='Archive/dl-course-1', collection_slug='deep-learning',
                          collection_title='Deep Learning Specialization'))
            db.add(Course(slug='dl-course-2', title='Course Two', description='', kind='course',
                          local_dir='Archive/dl-course-2', collection_slug='deep-learning',
                          collection_title='Deep Learning Specialization'))
            db.add(Course(slug='standalone', title='Standalone Course', description='', kind='course',
                          local_dir='Archive/standalone'))
            db.commit()

        body = self.client.get('/api/library/programs').json()
        self.assertEqual(body['total'], 1)
        program = body['programs'][0]
        self.assertEqual(program['collection_slug'], 'deep-learning')
        self.assertEqual(program['title'], 'Deep Learning Specialization')
        self.assertEqual(program['course_count'], 2)
        self.assertEqual({c['slug'] for c in program['courses']}, {'dl-course-1', 'dl-course-2'})

        # Standalone course still reachable through the flat course list.
        courses = self.client.get('/api/library/courses').json()
        self.assertEqual(courses['total'], 3)


if __name__ == '__main__':
    unittest.main()
