from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from fastapi.testclient import TestClient

from app.main import app
from app.services import coursera_api


NETSCAPE_COOKIES = '\n'.join([
    '# Netscape HTTP Cookie File',
    '.coursera.org\tTRUE\t/\tTRUE\t1900000000\tCAUTH\tsession-token-value',
    '.coursera.org\tTRUE\t/\tTRUE\t1900000000\tCSRF3-Token\t1.verify-token',
])

HEADER_COOKIES = 'CAUTH=session-token-value; CSRF3-Token=1.verify-token'


class ParseCookieTextTests(unittest.TestCase):
    def test_netscape_format(self):
        cookies = coursera_api.parse_cookie_text(NETSCAPE_COOKIES)
        self.assertEqual(cookies['CAUTH'], 'session-token-value')
        self.assertEqual(cookies['CSRF3-Token'], '1.verify-token')

    def test_httponly_comment_entry_is_parsed(self):
        text = '#HttpOnly_.coursera.org\tTRUE\t/\tTRUE\t1900000000\tCAUTH\tabc'
        cookies = coursera_api.parse_cookie_text(text)
        self.assertEqual(cookies['CAUTH'], 'abc')

    def test_header_format(self):
        cookies = coursera_api.parse_cookie_text(HEADER_COOKIES)
        self.assertEqual(cookies['CAUTH'], 'session-token-value')

    def test_comments_and_blanks_are_ignored(self):
        cookies = coursera_api.parse_cookie_text('# comment\n\n' + NETSCAPE_COOKIES)
        self.assertIn('CAUTH', cookies)


class SaveCookieTextTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='coursera-cookies-'))
        self.path = self.dir / 'cookies.txt'

    def test_requires_cauth(self):
        with self.assertRaises(coursera_api.CourseraApiError):
            coursera_api.save_cookie_text(str(self.path), 'OTHER=1')

    def test_writes_file_atomically(self):
        coursera_api.save_cookie_text(str(self.path), NETSCAPE_COOKIES)
        self.assertTrue(self.path.is_file())
        self.assertFalse(self.path.with_name('cookies.txt.tmp').exists())
        self.assertIn('CAUTH', self.path.read_text(encoding='utf-8'))

    def test_replaces_existing_file(self):
        self.path.write_text('old', encoding='utf-8')
        coursera_api.save_cookie_text(str(self.path), HEADER_COOKIES)
        self.assertNotIn('old', self.path.read_text(encoding='utf-8'))


class CourseraApiRoutesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='coursera-library-'))
        cls.cookies = Path(tempfile.mkdtemp(prefix='coursera-cookies-')) / 'cookies.txt'
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_import_cookies_and_session(self):
        response = self.client.post('/api/coursera/cookies', json={'content': NETSCAPE_COOKIES})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['cookies_exists'])
        # The cookie value itself must never be echoed back.
        self.assertNotIn('session-token-value', response.text)

        with mock.patch.object(
            coursera_api, 'check_session',
            return_value={'authenticated': True, 'user_id': '12345'},
        ):
            session = self.client.get('/api/coursera/session').json()
        self.assertTrue(session['authenticated'])
        self.assertEqual(session['user_id'], '12345')

    def test_import_cookies_rejects_missing_cauth(self):
        response = self.client.post('/api/coursera/cookies', json={'content': 'OTHER=1'})
        self.assertEqual(response.status_code, 400)

    def test_session_reports_missing_file(self):
        support.set_setting(library_root=str(self.library), media_root=str(self.library))
        with mock.patch(
            'app.services.settings.path_setting',
            return_value=str(self.cookies.with_name('missing.txt')),
        ):
            response = self.client.get('/api/coursera/session')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body['cookies_exists'])
        self.assertFalse(body['authenticated'])
        self.assertIn('missing', body['error'].lower() or '')

    def test_enrolled_reports_auth_error_without_http_error(self):
        with mock.patch.object(
            coursera_api, 'fetch_enrolled',
            side_effect=coursera_api.CourseraAuthError('session expired'),
        ):
            response = self.client.get('/api/coursera/enrolled')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body['authenticated'])
        self.assertIn('expired', body['error'])
        self.assertEqual(body['courses'], [])

    def test_enrolled_marks_library_courses_and_filters(self):
        # Put a real course in the library matching the enrolled slug.
        from app.models import Course

        with support.session() as db:
            db.add(Course(
                slug='machine-learning',
                title='Machine Learning',
                description='',
                kind='course',
                source_url='https://www.coursera.org/learn/machine-learning',
                local_dir='Archive/machine-learning',
                collection_slug='',
            ))
            db.commit()

        enrolled = {
            'courses': [{
                'id': 'c1', 'slug': 'machine-learning', 'title': 'Machine Learning Foundations',
                'description': 'Learn ML.', 'photo_url': None, 'partner_name': 'DeepLearning.AI',
            }, {
                'id': 'c2', 'slug': 'other-course', 'title': 'Other Course',
                'description': '', 'photo_url': None, 'partner_name': None,
            }],
            'programs': [],
        }
        with mock.patch.object(coursera_api, 'fetch_enrolled', return_value=enrolled):
            body = self.client.get('/api/coursera/enrolled').json()
        self.assertTrue(body['authenticated'])
        flags = {course['slug']: course['in_library'] for course in body['courses']}
        self.assertTrue(flags['machine-learning'])
        self.assertFalse(flags['other-course'])

        with mock.patch.object(coursera_api, 'fetch_enrolled', return_value=enrolled):
            body = self.client.get('/api/coursera/enrolled?q=machine').json()
        self.assertEqual([course['slug'] for course in body['courses']], ['machine-learning'])

    def test_enrolled_forwards_programs_with_library_counts(self):
        # A specialization enrollment creates only one course membership on Coursera, so
        # the service expands programs; the route must forward them with library counts.
        from app.models import Course

        with support.session() as db:
            db.add(Course(
                slug='foundations-of-data-science',
                title='Foundations of Data Science',
                description='',
                kind='course',
                source_url='https://www.coursera.org/learn/foundations-of-data-science',
                local_dir='Archive/foundations-of-data-science',
                collection_slug='google-advanced-data-analytics',
            ))
            db.commit()

        enrolled = {
            'courses': [{
                'id': 'k2', 'slug': 'foundations-of-data-science',
                'title': 'Foundations of Data Science',
                'description': '', 'photo_url': None, 'partner_name': 'Google',
            }],
            'programs': [{
                'slug': 'google-advanced-data-analytics',
                'title': 'Google Advanced Data Analytics',
                'description': 'Seven courses.',
                'photo_url': None,
                'partner_name': 'Google',
                'course_count': 7,
                'courses': [
                    {'id': 'k2', 'slug': 'foundations-of-data-science',
                     'title': 'Foundations of Data Science', 'description': '',
                     'photo_url': None, 'partner_name': 'Google'},
                    {'id': 'x1', 'slug': 'regression-and-spatial-modeling',
                     'title': 'Regression and Spatial Modeling', 'description': '',
                     'photo_url': None, 'partner_name': 'Google'},
                ],
            }],
        }
        with mock.patch.object(coursera_api, 'fetch_enrolled', return_value=enrolled):
            body = self.client.get('/api/coursera/enrolled').json()
        self.assertEqual(len(body['programs']), 1)
        program = body['programs'][0]
        self.assertEqual(program['slug'], 'google-advanced-data-analytics')
        self.assertEqual(program['course_count'], 7)
        self.assertEqual(program['in_library_courses'], 1)
        flags = {course['slug']: course['in_library'] for course in program['courses']}
        self.assertTrue(flags['foundations-of-data-science'])
        self.assertFalse(flags['regression-and-spatial-modeling'])

    def test_enrolled_refresh_flag_bypasses_cache(self):
        # A new enrollment made on coursera.org must be visible immediately: refresh=1
        # forwards force=True to the service so the server-side enrolled cache is bypassed.
        enrolled = {
            'courses': [{
                'id': 'c1', 'slug': 'machine-learning', 'title': 'Machine Learning Foundations',
                'description': '', 'photo_url': None, 'partner_name': None,
            }],
            'programs': [],
        }
        with mock.patch.object(coursera_api, 'fetch_enrolled', return_value=enrolled) as mocked:
            self.client.get('/api/coursera/enrolled?refresh=1')
        self.assertTrue(mocked.call_args.kwargs['force'])
        with mock.patch.object(coursera_api, 'fetch_enrolled', return_value=enrolled) as mocked:
            self.client.get('/api/coursera/enrolled')
        self.assertFalse(mocked.call_args.kwargs['force'])

    def test_inspect_course(self):
        api_response = {
            'elements': [{
                'id': 'abc', 'slug': 'machine-learning', 'name': 'Machine Learning',
                'description': 'Learn.', 'photoUrl': 'https://img.example/x.jpg',
                'partnerIds': ['p1'],
            }],
            'linked': {'partners.v1': [{'id': 'p1', 'name': 'DeepLearning.AI', 'squareLogo': None}]},
        }
        with mock.patch.object(
            coursera_api, '_http_get_json', return_value=(200, api_response),
        ), mock.patch.object(
            coursera_api, 'load_cookies', return_value={'CAUTH': 'x'},
        ):
            response = self.client.post('/api/coursera/inspect', json={'slug': 'machine-learning'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['type'], 'course')
        self.assertEqual(body['title'], 'Machine Learning')
        self.assertEqual(body['partner_name'], 'DeepLearning.AI')

    def test_inspect_specialization(self):
        api_response = {
            'elements': [{
                'id': 'spec1', 'name': 'Deep Learning Spec', 'description': 'Five courses.',
                'photoUrl': None, 'partnerIds': ['p1'],
                'courseIds': ['c1', 'c2'],
            }],
            'linked': {
                'partners.v1': [{'id': 'p1', 'name': 'DeepLearning.AI'}],
                'courses.v1': [
                    {'id': 'c1', 'slug': 'dl-1', 'name': 'Course One', 'description': '', 'photoUrl': None},
                    {'id': 'c2', 'slug': 'dl-2', 'name': 'Course Two', 'description': '', 'photoUrl': None},
                ],
            },
        }
        with mock.patch.object(
            coursera_api, '_http_get_json', return_value=(200, api_response),
        ), mock.patch.object(
            coursera_api, 'load_cookies', return_value={'CAUTH': 'x'},
        ):
            response = self.client.post('/api/coursera/inspect', json={'slug': 'deep-learning-spec'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['type'], 'specialization')
        self.assertEqual([course['slug'] for course in body['courses']], ['dl-1', 'dl-2'])

    def test_inspect_unknown_slug(self):
        with mock.patch.object(
            coursera_api, '_http_get_json', return_value=(200, {'elements': []}),
        ), mock.patch.object(
            coursera_api, 'load_cookies', return_value={'CAUTH': 'x'},
        ):
            response = self.client.post('/api/coursera/inspect', json={'slug': 'no-such-course'})
        self.assertEqual(response.status_code, 400)

    def test_inspect_rejects_invalid_slug(self):
        with mock.patch.object(
            coursera_api, 'load_cookies', return_value={'CAUTH': 'x'},
        ):
            response = self.client.post('/api/coursera/inspect', json={'slug': '../etc/passwd'})
        self.assertEqual(response.status_code, 400)


class PhotoEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='photo-library-'))
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def setUp(self):
        coursera_api._photo_cache.clear()

    def test_photo_redirects_to_coursera_image(self):
        api_response = {'elements': [{'slug': 'machine-learning', 'photoUrl': 'https://cdn.example/cover.jpg'}]}
        with mock.patch.object(
            coursera_api, '_http_get_json', return_value=(200, api_response),
        ):
            response = self.client.get('/api/coursera/photo/machine-learning', follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers['location'], 'https://cdn.example/cover.jpg')

    def test_photo_404_without_image(self):
        with mock.patch.object(
            coursera_api, '_http_get_json', return_value=(200, {'elements': []}),
        ):
            response = self.client.get('/api/coursera/photo/no-image-course')
        self.assertEqual(response.status_code, 404)

    def test_photo_rejects_invalid_slug(self):
        response = self.client.get('/api/coursera/photo/bad..slug')
        self.assertEqual(response.status_code, 404)


if __name__ == '__main__':
    unittest.main()
