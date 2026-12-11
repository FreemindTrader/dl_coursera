import json
import os
import tempfile
import unittest
from unittest import mock

from dl_coursera.media_export import manifest, organizer


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = 'wb' if isinstance(data, bytes) else 'w'
    kwargs = {} if isinstance(data, bytes) else {'encoding': 'UTF-8'}
    with open(path, mode, **kwargs) as ofs:
        ofs.write(data)


def _metadata():
    return {
        'type': 'Course',
        'id': 'course-1',
        'name': ' Demo: Course ',
        'slug': 'demo-course',
        'modules': [
            {
                'name': 'Week One',
                'slug': 'week-one',
                'lessons': [
                    {
                        'name': 'Lesson A',
                        'slug': 'lesson-a',
                        'items': [
                            {'type': 'Lecture', 'name': 'Intro', 'slug': 'intro'},
                            {'type': 'Lecture', 'name': 'Intro', 'slug': 'intro-2'},
                        ],
                    },
                    {
                        'name': 'Lesson B',
                        'slug': 'lesson-b',
                        'items': [
                            {
                                'type': 'Supplement',
                                'name': 'Reading',
                                'slug': 'reading',
                            }
                        ],
                    },
                ],
            },
            {
                'name': 'Week Two',
                'slug': 'week-two',
                'lessons': [
                    {
                        'name': 'Lesson C',
                        'slug': 'lesson-c',
                        'items': [
                            {'type': 'Lecture', 'name': 'Wrap Up', 'slug': 'wrap-up'}
                        ],
                    }
                ],
            },
        ],
    }


def build_archive(root):
    course = os.path.join(root, 'demo-course')
    _write(os.path.join(course, '.cache', 'crawl.json'), json.dumps(_metadata()))
    _write(
        os.path.join(course, '01@week-one', '01@lesson-a', '01@intro', '01@.mp4'),
        b'MEDIA-INTRO',
    )
    _write(
        os.path.join(course, '01@week-one', '01@lesson-a', '01@intro', '01@.en.srt'),
        '1\n00:00:00,000 --> 00:00:01,000\nhello\n',
    )
    _write(
        os.path.join(
            course, '01@week-one', '01@lesson-a', '02@intro-2', '01@.mp4'
        ),
        b'MEDIA-INTRO-2',
    )
    _write(
        os.path.join(
            course, '01@week-one', '01@lesson-a', '02@intro-2', '01@.srt'
        ),
        '1\n00:00:00,000 --> 00:00:01,000\nhello\n',
    )
    _write(
        os.path.join(
            course, '01@week-one', '01@lesson-a', '02@intro-2', 'notes.pdf'
        ),
        b'PDF',
    )
    reading = os.path.join(
        course, '01@week-one', '02@lesson-b', '01@reading'
    )
    _write(os.path.join(reading, '01@reading.mp4'), b'MEDIA-READING')
    _write(
        os.path.join(reading, '01@reading.ass'),
        '[Script Info]\n[Events]\n',
    )
    _write(os.path.join(reading, '01@reading.mp3'), b'MP3')
    _write(
        os.path.join(reading, '01@reading.html'),
        '<html><head><link href="../../../resource/jquery.js"></head>'
        '<body><audio src="01@reading.mp3"></audio>'
        '<a href="https://example.com">x</a></body></html>',
    )
    _write(
        os.path.join(
            course, '02@week-two', '01@lesson-c', '01@wrap-up', '01@.mp4'
        ),
        b'MEDIA-WRAP',
    )
    _write(os.path.join(course, 'resource', 'jquery.js'), '// jquery')
    _write(os.path.join(course, '01@week-one', 'syllabus.pdf'), b'SYLLABUS')
    return course


def _probe(path, **kwargs):
    return {
        'duration': 10.0,
        'streams': [
            {'type': 'video', 'codec': 'h264', 'language': '', 'title': ''},
            {'type': 'audio', 'codec': 'mp3', 'language': '', 'title': ''},
        ],
    }


class OrganizerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.course = build_archive(self.root)
        self.output = os.path.join(self.root, 'Media')
        patchers = [
            mock.patch.object(organizer.validator, 'probe', side_effect=_probe),
            mock.patch.object(
                organizer.validator,
                'validate_media',
                return_value={'ok': True, 'errors': [], 'duration': 10.0},
            ),
            mock.patch.object(
                organizer.validator, 'embedded_languages', return_value=set()
            ),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_uses_metadata_order_titles_and_duplicate_suffix(self):
        plan = organizer.build_plan(
            self.course,
            self.output,
            show_name='Demo Course',
            profile_name='skybox',
        )
        self.assertEqual(len(plan.episodes), 4)
        self.assertEqual(
            [(item.episode.season, item.episode.episode) for item in plan.episodes],
            [(1, 1), (1, 2), (1, 3), (2, 1)],
        )
        self.assertEqual(
            [item.episode.title for item in plan.episodes],
            ['Intro', 'Intro', 'Reading', 'Wrap Up'],
        )
        destinations = [
            os.path.basename(item.media_destination) for item in plan.episodes
        ]
        self.assertEqual(len(destinations), len(set(destinations)))
        self.assertIn('S01E02 - Intro.mp4', destinations)
        self.assertFalse(os.path.exists(self.output))

    def test_skybox_export_copies_media_subtitles_and_rewrites_html(self):
        result = organizer.export_library(
            [self.course], self.output, profile_name='skybox'
        )
        self.assertEqual(result['counts']['episodes'], 4)
        self.assertEqual(result['counts']['failures'], 0)
        show = os.path.join(self.output, 'Demo Course')
        season = os.path.join(show, 'Season 01')
        self.assertTrue(os.path.isfile(os.path.join(season, 'S01E01 - Intro.mp4')))
        self.assertTrue(
            os.path.isfile(os.path.join(season, 'S01E01 - Intro.en.srt'))
        )
        self.assertTrue(
            os.path.isfile(os.path.join(season, 'S01E03 - Reading.ass'))
        )
        self.assertTrue(
            os.path.isfile(os.path.join(show, 'Assets', '_resources', 'resource', 'jquery.js'))
        )
        html_path = os.path.join(
            show, 'Assets', 'S01E03 - Reading', '01@reading.html'
        )
        with open(html_path, encoding='UTF-8') as ifs:
            html = ifs.read()
        self.assertIn('../_resources/resource/jquery.js', html)
        self.assertIn('01@reading.mp3', html)
        self.assertNotIn('../../../resource', html)

        with open(
            os.path.join(self.course, '01@week-one', '02@lesson-b', '01@reading', '01@reading.html'),
            encoding='UTF-8',
        ) as ifs:
            self.assertIn('../../../resource/jquery.js', ifs.read())

        payload = manifest.load(self.output)
        self.assertEqual(len(payload['entries']), 4)
        self.assertTrue(all(entry['status'] == 'exported' for entry in payload['entries']))
        self.assertTrue(all(entry['validation']['ok'] for entry in payload['entries']))

    def test_repeat_export_is_stable_and_incremental(self):
        organizer.export_library([self.course], self.output, profile_name='skybox')
        with open(
            os.path.join(
                self.output, 'Demo Course', 'Season 01', 'S01E01 - Intro.mp4'
            ),
            'rb',
        ) as ifs:
            first = ifs.read()

        result = organizer.export_library(
            [self.course], self.output, profile_name='skybox'
        )
        self.assertEqual(result['counts']['episodes'], 4)
        self.assertEqual(
            result['shows'][0]['summary']['operations']['new_media'], 0
        )
        self.assertEqual(
            result['shows'][0]['summary']['operations']['unchanged'], 4
        )
        season = os.path.join(self.output, 'Demo Course', 'Season 01')
        names = os.listdir(season)
        self.assertFalse(any('(2)' in name for name in names))
        with open(os.path.join(season, 'S01E01 - Intro.mp4'), 'rb') as ifs:
            self.assertEqual(ifs.read(), first)
        self.assertTrue(all(
            entry['status'] == 'unchanged'
            for entry in manifest.load(self.output)['entries']
        ))

    def test_conflict_preserves_existing_file_until_explicit_replace(self):
        organizer.export_library([self.course], self.output, profile_name='skybox')
        destination = os.path.join(
            self.output, 'Demo Course', 'Season 01', 'S01E01 - Intro.mp4'
        )
        _write(destination, b'TAMPERED')

        payload = manifest.load(self.output)
        for entry in payload['entries']:
            if entry['season'] == 1 and entry['episode'] == 1:
                entry['source_fingerprint'] = 'tampered'
        manifest.save(self.output, payload)

        result = organizer.export_library(
            [self.course], self.output, profile_name='skybox'
        )
        self.assertEqual(result['counts']['conflicts'], 1)
        with open(destination, 'rb') as ifs:
            self.assertEqual(ifs.read(), b'TAMPERED')

        organizer.export_library(
            [self.course], self.output, profile_name='skybox', replace=True
        )
        with open(destination, 'rb') as ifs:
            self.assertEqual(ifs.read(), b'MEDIA-INTRO')

    def test_dry_run_writes_nothing(self):
        result = organizer.export_library(
            [self.course],
            os.path.join(self.root, 'DryMedia'),
            profile_name='skybox',
            dry_run=True,
        )
        self.assertTrue(result['dry_run'])
        self.assertFalse(os.path.exists(os.path.join(self.root, 'DryMedia')))
        self.assertEqual(result['shows'][0]['summary']['operations']['new_media'], 4)

    def test_plex_profile_embeds_subtitles_in_mkv(self):
        plan = organizer.build_plan(
            self.course,
            self.output,
            show_name='Demo Course',
            profile_name='plex',
        )
        self.assertEqual(
            [item.mux for item in plan.episodes],
            [True, True, True, False],
        )
        for item in plan.episodes:
            expected = '.mkv' if item.mux else '.mp4'
            self.assertTrue(item.media_destination.endswith(expected))
            self.assertFalse(item.subtitle_destinations)

    def test_hardlink_mode_links_media_when_supported(self):
        source = os.path.join(
            self.course, '01@week-one', '01@lesson-a', '01@intro', '01@.mp4'
        )
        probe = os.path.join(self.root, 'probe-link')
        try:
            os.link(source, probe)
            os.remove(probe)
        except OSError:
            self.skipTest('hardlinks are not supported on this filesystem')

        organizer.export_library(
            [self.course],
            self.output,
            profile_name='skybox',
            copy_mode='hardlink',
        )
        destination = os.path.join(
            self.output, 'Demo Course', 'Season 01', 'S01E01 - Intro.mp4'
        )
        self.assertEqual(os.stat(source).st_ino, os.stat(destination).st_ino)


if __name__ == '__main__':
    unittest.main()
