import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dl_coursera_run as cli
from dl_coursera import reading_audio
from dl_coursera.Crawler import Crawler, _active_branch_id
from dl_coursera.DLTaskGatherer import DLTaskGatherer, _audio_extension
from dl_coursera.define import CourseMaterialSupplementItemCML


def _course_with_supplement(url_audio=None):
    return {
        'type': 'Course',
        'slug': 'demo-course',
        'name': 'Demo Course',
        'references': [],
        'modules': [
            {
                'slug': 'module',
                'lessons': [
                    {
                        'slug': 'lesson',
                        'items': [
                            {
                                'type': 'Supplement',
                                'id': 'item-id',
                                'name': 'Course Overview',
                                'slug': 'course-overview',
                                'url_audio': url_audio,
                                'items': [
                                    {
                                        'type': 'CML',
                                        'html': '<p>Hello narration</p>',
                                        'assets': [],
                                        'text': 'Hello narration',
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
    }


class TestActiveBranchId(unittest.TestCase):
    def test_selects_latest_active_session(self):
        sessions = {
            'elements': [
                {
                    'id': 'old',
                    'branchId': 'branch-old',
                    'startedAt': 1000,
                    'endedAt': 2000,
                },
                {
                    'id': 'active',
                    'branchId': 'branch-active',
                    'startedAt': 3000,
                    'endedAt': 9999999999999,
                },
                {
                    'id': 'newer-active',
                    'branchId': 'branch-newer',
                    'startedAt': 4000,
                    'endedAt': 9999999999999,
                },
            ]
        }
        with patch.object(Crawler, '_get', return_value=sessions):
            self.assertEqual(_active_branch_id(None, 'course-id'), 'branch-newer')

    def test_returns_none_without_branch(self):
        with patch.object(Crawler, '_get', return_value={'elements': [{'id': 'x'}]}):
            self.assertIsNone(_active_branch_id(None, 'course-id'))


class TestAudioExtension(unittest.TestCase):
    def test_signed_url_uses_path_extension(self):
        url = 'https://example.org/audio/en.mp3?X-Amz-Expires=21599&token=abc'
        self.assertEqual(_audio_extension(url), 'mp3')

    def test_unknown_extension_falls_back_to_mp3(self):
        self.assertEqual(_audio_extension('https://example.org/audio/en'), 'mp3')


class TestReadingTaskGathering(unittest.TestCase):
    def test_audio_task_and_html_player(self):
        url_audio = 'https://example.org/audio/en.mp3?X-Amz-Expires=21599'
        with tempfile.TemporaryDirectory() as outdir:
            gatherer = DLTaskGatherer(
                soc=_course_with_supplement(url_audio),
                outdir=outdir,
                download_reading_audio=True,
            )
            tasks = gatherer.gather()

            audio = [t for t in tasks if t['url'] == url_audio]
            self.assertEqual(len(audio), 1)
            self.assertTrue(audio[0]['filename'].endswith('01@course-overview.mp3'))

            html_path = audio[0]['filename'].replace('.mp3', '.html')
            with open(html_path, encoding='UTF-8') as ifs:
                html = ifs.read()
            self.assertIn('<p>Hello narration</p>', html)
            self.assertIn('src="01@course-overview.mp3"', html)
            self.assertIn('<audio controls preload="metadata"', html)

            self.assertEqual(len(gatherer.audio_manifest), 1)
            self.assertEqual(gatherer.audio_manifest[0]['text'], 'Hello narration')

    def test_no_audio_without_flag(self):
        url_audio = 'https://example.org/audio/en.mp3'
        with tempfile.TemporaryDirectory() as outdir:
            gatherer = DLTaskGatherer(
                soc=_course_with_supplement(url_audio),
                outdir=outdir,
                download_reading_audio=False,
            )
            tasks = gatherer.gather()
            self.assertEqual([t for t in tasks if t['url'] == url_audio], [])
            self.assertEqual(gatherer.audio_manifest, [])

    def test_no_audio_without_url(self):
        with tempfile.TemporaryDirectory() as outdir:
            gatherer = DLTaskGatherer(
                soc=_course_with_supplement(None),
                outdir=outdir,
                download_reading_audio=True,
            )
            tasks = gatherer.gather()
            self.assertEqual([t for t in tasks if 'example.org' in t['url']], [])
            self.assertEqual(gatherer.audio_manifest, [])

    def test_cml_item_keeps_extracted_text(self):
        item = CourseMaterialSupplementItemCML(
            html='<p>Hello</p>', assets=[], text='Hello'
        )
        self.assertEqual(item['text'], 'Hello')


class TestCliIntegration(unittest.TestCase):
    def test_options_for_cache_tracks_audio(self):
        options = cli._options_for_cache(
            {'quiz': False, 'download_reading_audio': True}
        )
        self.assertEqual(
            options, {'quiz': False, 'download_reading_audio': True}
        )

    def test_refresh_cache_invalidates_when_audio_option_changes(self):
        with tempfile.TemporaryDirectory() as outdir:
            os.makedirs(cli._dir_cache(outdir, 'demo'))
            options_file = cli._file_json_options(outdir, 'demo')
            with open(options_file, 'w', encoding='UTF-8') as ofs:
                json.dump(
                    {'quiz': False, 'download_reading_audio': False}, ofs
                )

            pkl = cli._file_pkl_crawl(outdir, 'demo')
            pkl_json = os.path.splitext(pkl)[0] + '.json'
            for path in (pkl, pkl_json):
                with open(path, 'w', encoding='UTF-8') as ofs:
                    ofs.write('old')

            cli._refresh_cache(
                outdir,
                'demo',
                {'quiz': False, 'download_reading_audio': True},
            )

            self.assertFalse(os.path.exists(pkl))
            self.assertFalse(os.path.exists(pkl_json))
            with open(options_file, encoding='UTF-8') as ifs:
                self.assertEqual(
                    json.load(ifs),
                    {'quiz': False, 'download_reading_audio': True},
                )

    def test_cli_help_exposes_new_options(self):
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        proc = subprocess.run(
            [sys.executable, os.path.join(repo_root, 'dl_coursera_run.py'), '--help'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)
        for flag in (
            '--download-reading-audio',
            '--generate-audio-subtitles',
            '--generate-audio-mp4',
            '--alignment-device',
        ):
            self.assertIn(flag, proc.stdout)

    def test_postprocess_invokes_optional_generators(self):
        with tempfile.TemporaryDirectory() as outdir:
            audio = os.path.join(outdir, '01@course.mp3')
            with open(audio, 'wb') as ofs:
                ofs.write(b'audio')
            manifest = [
                {
                    'audio': audio,
                    'basename': '01@course',
                    'text': 'Hello narration',
                    'name': 'Course Overview',
                }
            ]
            with patch.object(
                reading_audio,
                'generate_subtitles',
                return_value=(
                    [{'start': 0.0, 'end': 1.0, 'text': 'Hello'}],
                    ('a.srt', 'a.ass'),
                    {
                        'coverage': 1.0,
                        'timed_words': 2,
                        'source_words': 2,
                        'max_cue_duration': 1.0,
                        'unresolved_sentences': [],
                    },
                ),
            ) as generate, patch.object(
                reading_audio, 'create_mp4', return_value='a.mp4'
            ) as mp4:
                cli._postprocess_reading_audio(
                    manifest,
                    generate_subtitle_files=True,
                    generate_mp4=True,
                    alignment_device='cpu',
                )

            generate.assert_called_once()
            self.assertEqual(
                generate.call_args.args[0], audio
            )
            self.assertTrue(generate.call_args.kwargs['return_stats'])
            self.assertEqual(
                generate.call_args.kwargs['report_path'],
                os.path.join(outdir, '01@course.subtitle-report.json'),
            )
            mp4.assert_called_once_with(
                audio, os.path.join(outdir, '01@course.mp4')
            )


if __name__ == '__main__':
    unittest.main()
