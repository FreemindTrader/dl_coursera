from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support  # noqa: I001  (must run before app imports to isolate the DB)

from app import config
from app.models import DownloadJob
from app.services import downloads


class TargetParsingTests(unittest.TestCase):
    def test_progress_regex_reads_tqdm_percentage(self):
        self.assertEqual(downloads.PERCENT_PATTERN.search('██ [ 21%] 20/96 Crawling...').group(1), '21')
        self.assertEqual(downloads.PERCENT_PATTERN.search('[100%] 1468/1468 Downloading...').group(1), '100')
        self.assertIsNone(downloads.PERCENT_PATTERN.search('Starting downloader'))

    def test_course_url_is_accepted(self):
        self.assertEqual(
            downloads.parse_target('https://www.coursera.org/learn/machine-learning'),
            ('machine-learning', False),
        )

    def test_certificate_url_is_a_specialization(self):
        self.assertEqual(
            downloads.parse_target(
                'https://www.coursera.org/professional-certificates/ibm-rag-and-agentic-ai'
            ),
            ('ibm-rag-and-agentic-ai', True),
        )

    def test_specialization_url_is_a_specialization(self):
        slug, spec = downloads.parse_target(
            'https://www.coursera.org/specializations/data-science'
        )
        self.assertEqual(slug, 'data-science')
        self.assertTrue(spec)

    def test_missing_scheme_is_tolerated(self):
        self.assertEqual(
            downloads.parse_target('www.coursera.org/learn/demo-course'),
            ('demo-course', False),
        )

    def test_non_coursera_host_is_rejected(self):
        with self.assertRaises(downloads.DownloadError):
            downloads.parse_target('https://example.com/learn/demo-course')

    def test_credentials_are_rejected(self):
        with self.assertRaises(downloads.DownloadError):
            downloads.parse_target('https://user:pass@www.coursera.org/learn/demo-course')

    def test_invalid_slug_is_rejected(self):
        with self.assertRaises(downloads.DownloadError):
            downloads.parse_target('https://www.coursera.org/learn/bad slug')


class CommandTests(unittest.TestCase):
    def test_command_contains_cli_flags(self):
        job = DownloadJob(slug='demo', spec=True, destination=r'C:\Coursera\Archive')
        command = downloads.build_command(
            job,
            python='python',
            cookies_path='cookies.txt',
            options={'quizzes': True, 'reading_audio': True, 'subtitles': 'en'},
            script=Path('dl_coursera_run.py'),
        )
        self.assertEqual(command[0], 'python')
        self.assertIn('--spec', command)
        self.assertIn('--cookies', command)
        self.assertIn('--quiz', command)
        self.assertIn('--download-reading-audio', command)
        self.assertEqual(command[-2:], ['--subtitles', 'en'])


class JobLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='download-library-'))
        cls.fake = Path(tempfile.mkdtemp(prefix='fake-downloader-')) / 'fake_dl.py'
        cls.fake.write_text(
            'import sys\nprint("Downloading demo")\nprint("Done :-)")\nsys.exit(0)\n',
            encoding='utf-8',
        )
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))

    def test_job_runs_and_completes(self):
        with support.session() as session:
            job = downloads.create_job(
                session,
                url='https://www.coursera.org/learn/demo-course',
                destination=str(self.library),
                options={},
            )
            job_id = job.id
        with mock.patch.object(config, 'DOWNLOADER_SCRIPT', self.fake), mock.patch(
            'app.services.downloads.get_settings',
            return_value={
                'downloader_python': sys.executable,
                'cookies_path': '',
                'library_root': str(self.library),
                'media_root': str(self.library),
                'download_dir': str(self.library),
            },
        ):
            downloads.run_job(job_id)

        with support.session() as session:
            job = session.get(DownloadJob, job_id)
            self.assertEqual(job.status, 'completed')
            self.assertEqual(job.progress, 100.0)
            self.assertTrue(job.log_path)
            self.assertIn('courses', job.message)
        log = downloads.file_log(job_id)
        self.assertTrue(any('Done :-)' in line for line in log))

    def test_destination_outside_library_is_rejected(self):
        outside = Path(tempfile.mkdtemp(prefix='outside-download-'))
        with support.session() as session:
            with self.assertRaises(downloads.DownloadError):
                downloads.create_job(
                    session,
                    url='https://www.coursera.org/learn/demo-course',
                    destination=str(outside),
                    options={},
                )

    def test_cancel_unknown_job_returns_false(self):
        self.assertFalse(downloads.cancel_job(99999))

    def test_resume_requeues_only_in_flight_jobs(self):
        with support.session() as session:
            running = DownloadJob(
                slug='demo-running', url='https://www.coursera.org/learn/demo-running',
                destination=str(self.library), status='running', progress=10.8,
            )
            importing = DownloadJob(
                slug='demo-importing', url='https://www.coursera.org/learn/demo-importing',
                destination=str(self.library), status='importing', progress=95.0,
            )
            completed = DownloadJob(
                slug='demo-done', url='https://www.coursera.org/learn/demo-done',
                destination=str(self.library), status='completed', progress=100.0,
            )
            failed = DownloadJob(
                slug='demo-failed', url='https://www.coursera.org/learn/demo-failed',
                destination=str(self.library), status='failed',
            )
            session.add_all([running, importing, completed, failed])
            session.commit()
            running_id, importing_id = running.id, importing.id
            completed_id, failed_id = completed.id, failed.id

        with mock.patch.object(downloads, 'start_job') as start:
            resumed = downloads.resume_interrupted_jobs()

        self.assertEqual(resumed, 2)
        self.assertEqual(
            sorted(call.args[0] for call in start.call_args_list),
            sorted([running_id, importing_id]),
        )
        with support.session() as session:
            self.assertEqual(session.get(DownloadJob, running_id).status, 'queued')
            self.assertEqual(
                session.get(DownloadJob, running_id).message, 'Resumed after restart'
            )
            self.assertEqual(session.get(DownloadJob, importing_id).status, 'queued')
            self.assertEqual(session.get(DownloadJob, completed_id).status, 'completed')
            self.assertEqual(session.get(DownloadJob, failed_id).status, 'failed')


class DownloadApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from app.main import app

        support.reset_database()
        cls.library = Path(tempfile.mkdtemp(prefix='download-api-'))
        support.set_setting(library_root=str(cls.library), media_root=str(cls.library))
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_invalid_url_returns_400(self):
        response = self.client.post('/api/downloads', json={'url': 'https://example.com/x'})
        self.assertEqual(response.status_code, 400)

    def test_missing_job_returns_404(self):
        self.assertEqual(self.client.get('/api/downloads/9999').status_code, 404)


if __name__ == '__main__':
    unittest.main()
