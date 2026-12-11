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
            '--generate-jellyfin-nfo',
            '--jellyfin-organization',
            '--jellyfin-metadata-only',
            '--jellyfin-artwork',
            '--fetch-certificate',
        ):
            self.assertIn(option, completed.stdout)

    def test_metadata_only_jellyfin_export_needs_no_network_or_media(self):
        import xml.etree.ElementTree as ET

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
                    'jellyfin',
                    '--jellyfin-metadata-only',
                    '--jellyfin-artwork',
                    'off',
                    '--media-output',
                    output,
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn('[metadata only]', completed.stdout)
            self.assertNotIn('estimated new data', completed.stdout)
            show = os.path.join(output, 'Demo Course')
            self.assertTrue(os.path.isfile(os.path.join(show, 'tvshow.nfo')))
            root = ET.parse(os.path.join(show, 'tvshow.nfo')).getroot()
            self.assertEqual(root.findtext('title'), 'Demo: Course')
            season = os.path.join(show, 'Season 01')
            self.assertTrue(os.path.isfile(os.path.join(season, 'season.nfo')))
            self.assertTrue(
                os.path.isfile(os.path.join(season, 'S01E01 - Intro.nfo'))
            )
            self.assertFalse(any(name.endswith('.mp4') for name in os.listdir(season)))
            self.assertFalse(
                any(name.startswith('poster') for name in os.listdir(show))
            )

    def test_certificate_organization_maps_courses_to_seasons(self):
        import xml.etree.ElementTree as ET

        from test.test_jellyfin_nfo import _build_spec_archive

        with tempfile.TemporaryDirectory() as tmpdir:
            spec = _build_spec_archive(tmpdir)
            output = os.path.join(tmpdir, 'Library')
            completed = subprocess.run(
                [
                    sys.executable,
                    SCRIPT,
                    '--media-export-only',
                    '--media-source',
                    spec,
                    '--jellyfin-organization',
                    'certificate',
                    '--media-profile',
                    'jellyfin',
                    '--jellyfin-metadata-only',
                    '--jellyfin-artwork',
                    'off',
                    '--media-output',
                    output,
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn('metadata only', completed.stdout)
            self.assertIn('2 season(s)', completed.stdout)
            show = os.path.join(output, 'IBM RAG & Agentic AI')
            tvshow = ET.parse(os.path.join(show, 'tvshow.nfo')).getroot()
            self.assertEqual(tvshow.findtext('title'), 'IBM RAG & Agentic AI')
            season_two = ET.parse(
                os.path.join(show, 'Season 02', 'season.nfo')
            ).getroot()
            self.assertEqual(season_two.findtext('seasonnumber'), '2')
            self.assertEqual(season_two.findtext('title'), 'Course Two')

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
