import os
import subprocess
import sys
import tempfile
import unittest

from test.test_media_export import build_archive

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, 'dl_coursera_run.py')


class MediaCliTests(unittest.TestCase):
    def test_help_exposes_export_options(self):
        completed = subprocess.run(
            [sys.executable, SCRIPT, '--help'],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertEqual(completed.returncode, 0)
        for option in (
            '--export-media-library',
            '--media-export-only',
            '--media-profile',
            '--media-output',
            '--media-dry-run',
            '--media-copy-mode',
            '--media-embed-subtitles',
            '--media-season-mode',
            '--media-replace',
        ):
            self.assertIn(option, completed.stdout)

    def test_export_only_dry_run_needs_no_cookies_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            course = build_archive(tmpdir)
            output = os.path.join(tmpdir, 'Library')
            completed = subprocess.run(
                [
                    sys.executable,
                    SCRIPT,
                    '--media-export-only',
                    '--media-source',
                    course,
                    '--media-profile',
                    'skybox',
                    '--media-output',
                    output,
                    '--media-dry-run',
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn('DRY RUN', completed.stdout)
            self.assertIn('S01E01', completed.stdout)
            self.assertFalse(os.path.exists(output))

    def test_normal_mode_still_requires_cookies(self):
        completed = subprocess.run(
            [sys.executable, SCRIPT, 'some-course', '--export-media-library'],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn('--cookies is required', completed.stderr)

    def test_output_inside_archive_is_rejected(self):
        from dl_coursera.media_export import organizer

        with tempfile.TemporaryDirectory() as tmpdir:
            course = build_archive(tmpdir)
            with self.assertRaises(ValueError):
                organizer.build_plan(
                    course,
                    os.path.join(course, 'Media'),
                    show_name='Demo',
                )


if __name__ == '__main__':
    unittest.main()
