import datetime
import json
import os
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

from dl_coursera import certificate
from dl_coursera.media_export import artwork, jellyfin, manifest, organizer
from test.test_media_export import _write


def _png(width, height):
    return (
        b'\x89PNG\r\n\x1a\n'
        + b'\x00\x00\x00\rIHDR'
        + struct.pack('>II', width, height)
        + b'\x08\x06\x00\x00\x00'
    )


def _jpeg(width, height):
    app0 = (
        b'\xff\xe0'
        + struct.pack('>H', 16)
        + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    )
    sof0 = (
        b'\xff\xc0'
        + struct.pack('>H', 17)
        + b'\x08'
        + struct.pack('>HH', height, width)
        + b'\x03'
        + b'\x01\x11\x00\x02\x11\x00\x03\x11\x00'
    )
    return b'\xff\xd8' + app0 + sof0


def _webp_vp8x(width, height):
    return (
        b'RIFF'
        + struct.pack('<I', 22)
        + b'WEBP'
        + b'VP8X'
        + struct.pack('<I', 10)
        + b'\x00\x00\x00\x00'
        + (width - 1).to_bytes(3, 'little')
        + (height - 1).to_bytes(3, 'little')
    )


def _webp_vp8l(width, height):
    bits = (width - 1) | ((height - 1) << 14)
    return (
        b'RIFF'
        + struct.pack('<I', 17)
        + b'WEBP'
        + b'VP8L'
        + struct.pack('<I', 5)
        + b'\x2f'
        + struct.pack('<I', bits)
    )


def _course(slug, name, item_one, item_two):
    return {
        'type': 'Course',
        'id': 'course-' + slug,
        'name': ' %s ' % name,
        'slug': slug,
        'description': ' %s description with <tags> & symbols ' % name,
        'partner': ' IBM ',
        'brandingImage': 'https://images.example/branding-200x50.jpg',
        'promoPhoto': 'https://images.example/promo-1200x1200.jpg',
        'modules': [
            {
                'id': 'module-' + slug,
                'name': 'Module <One> & More',
                'slug': 'module-one',
                'description': ' Module <description> & details ',
                'lessons': [
                    {
                        'name': 'Lesson One',
                        'slug': 'lesson-one',
                        'items': [
                            {
                                'id': 'item-' + slug + '-1',
                                'name': item_one,
                                'slug': 'item-one',
                                'type': 'Lecture',
                            },
                            {
                                'id': 'item-' + slug + '-2',
                                'name': item_two,
                                'slug': 'item-two',
                                'type': 'Lecture',
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _spec_payload():
    return {
        'type': 'Spec',
        'id': 'spec-1',
        'name': ' IBM RAG & Agentic AI ',
        'slug': 'ibm-rag-and-agentic-ai',
        'courses': [
            _course('course-one', 'Course One & More', 'Item <One>', 'Item Two'),
            _course('course-two', 'Course Two', 'Second Item One', 'Second Item Two'),
        ],
    }


def _certificate_payload():
    return {
        'id': 'child~spec-1',
        'slug': 'ibm-rag-and-agentic-ai',
        'title': ' IBM RAG & Agentic AI ',
        'description': ' Certificate <description> & details ',
        'tagline': ' Build & ship agents ',
        'partner': ' IBM ',
        'logo_url': 'https://images.example/logo-600x600.png',
        'launched_at': 1774891316221,
        'premiered': '2026-03-30',
        'url': (
            'https://www.coursera.org/professional-certificates/'
            'ibm-rag-and-agentic-ai'
        ),
        'courses': [
            {
                'id': 'course-course-one',
                'slug': 'course-one',
                'title': ' Course One & More ',
                'description': ' Course one <description> ',
                'order': 1,
                'logo_url': 'https://images.example/one-branding.jpg',
                'poster_url': 'https://images.example/one-poster.jpg',
                'url': 'https://www.coursera.org/learn/course-one',
            },
            {
                'id': 'course-course-two',
                'slug': 'course-two',
                'title': 'Course Two',
                'description': 'Course two description',
                'order': 2,
                'logo_url': 'https://images.example/two-branding.jpg',
                'poster_url': 'https://images.example/two-poster.jpg',
                'url': 'https://www.coursera.org/learn/course-two',
            },
        ],
    }


def _build_spec_archive(root):
    spec = os.path.join(root, 'ibm-rag-and-agentic-ai')
    payload = _spec_payload()
    _write(os.path.join(spec, '.cache', 'crawl.json'), json.dumps(payload))
    _write(
        os.path.join(spec, '.cache', 'certificate.json'),
        json.dumps(_certificate_payload()),
    )
    for index, course in enumerate(payload['courses'], start=1):
        course_dir = os.path.join(spec, '%02d@%s' % (index, course['slug']))
        module_dir = os.path.join(course_dir, '01@module-one')
        for item_index, item in enumerate(
            course['modules'][0]['lessons'][0]['items'], start=1
        ):
            _write(
                os.path.join(
                    module_dir,
                    '01@lesson-one',
                    '%02d@%s' % (item_index, item['slug']),
                    '01@.mp4',
                ),
                b'MEDIA-%s-%d' % (course['slug'].encode(), item_index),
            )
    return spec


def _probe(path, **kwargs):
    return {'duration': 660.0}


def _no_network(*args, **kwargs):
    raise AssertionError('network access is not allowed in offline metadata runs')


class NfoBuilderTests(unittest.TestCase):
    def test_show_season_episode_xml_is_escaped_and_integer_sanitized(self):
        show = jellyfin.ShowInfo(
            title='Tom & Jerry <Course>',
            description='Line one\nLine two & more',
            studio='IBM & Co',
            premiered='2026-03-30',
            unique_id='course-1',
        )
        season = jellyfin.SeasonInfo(
            number='3',
            title='Season & Three',
            description='Module <plot>',
            show_title='Tom & Jerry <Course>',
        )
        episode = jellyfin.EpisodeInfo(
            season='3',
            number='7',
            title='Episode <One> & Two',
            show_title='Tom & Jerry <Course>',
            runtime_minutes=10.7,
            unique_id='item-1',
        )

        season_xml = ET.tostring(jellyfin.build_season(season), encoding='utf-8')
        self.assertEqual(season_xml.count(b'<seasonnumber>3</seasonnumber>'), 1)
        episode_xml = ET.tostring(
            jellyfin.build_episode(episode), encoding='utf-8'
        )
        self.assertIn(b'<season>3</season>', episode_xml)
        self.assertIn(b'<episode>7</episode>', episode_xml)
        self.assertIn(b'<runtime>10</runtime>', episode_xml)
        self.assertIn(b'&amp;', episode_xml)
        self.assertIn(b'&lt;', episode_xml)
        self.assertNotIn(b'<One>', episode_xml)

        parsed = ET.fromstring(episode_xml)
        self.assertEqual(parsed.findtext('title'), 'Episode <One> & Two')
        self.assertEqual(parsed.findtext('season'), '3')
        self.assertEqual(parsed.findtext('episode'), '7')

        show_root = jellyfin.build_tvshow(show)
        self.assertEqual(show_root.findtext('year'), '2026')
        self.assertEqual(
            show_root.find('uniqueid').attrib,
            {'type': 'coursera', 'default': 'true'},
        )

    def test_missing_optional_values_are_omitted(self):
        root = jellyfin.build_tvshow(jellyfin.ShowInfo(title='Course'))
        self.assertIsNone(root.find('plot'))
        self.assertIsNone(root.find('uniqueid'))
        self.assertEqual(root.findtext('title'), 'Course')


class NfoGenerationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_generate_is_idempotent_and_validates(self):
        show_dir = os.path.join(self.root, 'Show')
        show = jellyfin.ShowInfo(title='Show', unique_id='course-1')
        seasons = [jellyfin.SeasonInfo(number=1, title='Season One')]
        episodes = [
            (
                jellyfin.EpisodeInfo(
                    season=1,
                    number=1,
                    title='First',
                    show_title='Show',
                    unique_id='item-1',
                ),
                os.path.join(show_dir, 'Season 01', 'S01E01 - First.mkv'),
            )
        ]
        media = os.path.join(show_dir, 'Season 01', 'S01E01 - First.mkv')
        _write(media, b'MEDIA')

        first = jellyfin.generate_jellyfin_metadata(show_dir, show, seasons, episodes)
        self.assertEqual(first['written'], 3)
        self.assertEqual(first['unchanged'], 0)

        second = jellyfin.generate_jellyfin_metadata(show_dir, show, seasons, episodes)
        self.assertEqual(second['written'], 0)
        self.assertEqual(second['unchanged'], 3)

        report = jellyfin.validate_library(show_dir)
        self.assertTrue(report['ok'], report['errors'])
        self.assertEqual(report['episode_count'], 1)
        self.assertEqual(report['media_count'], 1)
        self.assertEqual(report['missing_artwork'], ['poster', 'fanart'])

    def test_validate_library_reports_missing_and_orphan_nfo(self):
        show_dir = os.path.join(self.root, 'Show')
        _write(os.path.join(show_dir, 'tvshow.nfo'), '<tvshow><title>S</title></tvshow>')
        season_dir = os.path.join(show_dir, 'Season 01')
        _write(os.path.join(season_dir, 'season.nfo'), '<season><title>1</title></season>')
        _write(os.path.join(season_dir, 'S01E01 - A.mkv'), b'MEDIA')
        _write(os.path.join(season_dir, 'S01E02 - B.mkv.nfo'), '<episodedetails><title>B</title></episodedetails>')

        report = jellyfin.validate_library(show_dir)
        self.assertFalse(report['ok'])
        self.assertEqual(report['missing_nfo'], [os.path.join(season_dir, 'S01E01 - A.mkv')])
        self.assertTrue(report['errors'])

    def test_validate_nfo_rejects_wrong_root_or_missing_title(self):
        path = os.path.join(self.root, 'movie.nfo')
        _write(path, '<movie><title>X</title></movie>')
        self.assertFalse(jellyfin.validate_nfo(path)['ok'])
        _write(path, '<tvshow><plot>no title</plot></tvshow>')
        self.assertFalse(jellyfin.validate_nfo(path)['ok'])
        _write(path, '<tvshow><title>X</title></tvshow>')
        self.assertTrue(jellyfin.validate_nfo(path)['ok'])


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_image_size_and_suitability(self):
        square = os.path.join(self.root, 'square.png')
        _write(square, _png(1200, 1200))
        landscape = os.path.join(self.root, 'wide.jpg')
        _write(landscape, _jpeg(1280, 720))
        tiny = os.path.join(self.root, 'tiny.png')
        _write(tiny, _png(200, 50))
        broken = os.path.join(self.root, 'broken.jpg')
        _write(broken, b'not an image')

        self.assertEqual(artwork.image_size(square), (1200, 1200))
        self.assertEqual(artwork.image_size(landscape), (1280, 720))
        self.assertEqual(artwork.image_size(broken), (0, 0))

        webp_vp8x = os.path.join(self.root, 'square.webp')
        _write(webp_vp8x, _webp_vp8x(1024, 1024))
        self.assertEqual(artwork.image_size(webp_vp8x), (1024, 1024))
        self.assertTrue(artwork.suitable_poster(webp_vp8x))
        webp_vp8l = os.path.join(self.root, 'lossless.webp')
        _write(webp_vp8l, _webp_vp8l(1280, 720))
        self.assertEqual(artwork.image_size(webp_vp8l), (1280, 720))
        self.assertTrue(artwork.suitable_fanart(webp_vp8l))

        self.assertTrue(artwork.suitable_poster(square))
        self.assertFalse(artwork.suitable_poster(landscape))
        self.assertTrue(artwork.suitable_fanart(landscape))
        self.assertFalse(artwork.suitable_fanart(square))
        self.assertTrue(artwork.suitable_backdrop(square))
        self.assertTrue(artwork.suitable_backdrop(landscape))
        self.assertFalse(artwork.suitable_poster(tiny))
        self.assertFalse(artwork.suitable_backdrop(tiny))

    def test_copy_image_is_byte_stable(self):
        source = os.path.join(self.root, 'source.png')
        destination = os.path.join(self.root, 'out', 'poster.png')
        _write(source, _png(800, 800))
        self.assertEqual(artwork.copy_image(source, destination), 'exported')
        self.assertEqual(artwork.copy_image(source, destination), 'kept')
        _write(destination, b'changed')
        self.assertEqual(artwork.copy_image(source, destination), 'conflict')


class CertificateOrganizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.spec = _build_spec_archive(self.root)
        self.output = os.path.join(self.root, 'Library')
        patchers = [
            mock.patch.object(organizer.validator, 'probe', side_effect=_probe),
            mock.patch.object(
                organizer.validator,
                'validate_media',
                return_value={'ok': True, 'errors': [], 'duration': 660.0},
            ),
            mock.patch.object(
                organizer.validator, 'embedded_languages', return_value=set()
            ),
            mock.patch.object(
                organizer.artwork, 'extract_thumbnail', return_value='kept'
            ),
            mock.patch.object(
                organizer.artwork, 'cache_remote_image', side_effect=_no_network
            ),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def _export(self):
        return organizer.export_certificate_library(
            self.spec,
            self.output,
            certificate_payload=_certificate_payload(),
            profile_name='jellyfin',
            metadata_only=True,
            generate_nfo=True,
            download_artwork=False,
        )

    def test_certificate_show_with_courses_as_seasons(self):
        result = self._export()
        self.assertEqual(result['counts']['episodes'], 4)
        self.assertEqual(result['counts']['failures'], 0)
        self.assertEqual(
            [(item.episode.season, item.episode.episode) for item in result['plan'].episodes],
            [(1, 1), (1, 2), (2, 1), (2, 2)],
        )
        self.assertEqual(
            [item.episode.title for item in result['plan'].episodes],
            ['Item <One>', 'Item Two', 'Second Item One', 'Second Item Two'],
        )
        show_dir = os.path.join(self.output, 'IBM RAG & Agentic AI')
        self.assertTrue(os.path.isfile(os.path.join(show_dir, 'tvshow.nfo')))
        self.assertFalse(
            any(name.endswith('.mp4') for name in os.listdir(os.path.join(show_dir, 'Season 01')))
        )

        show = ET.parse(os.path.join(show_dir, 'tvshow.nfo')).getroot()
        self.assertEqual(show.findtext('title'), 'IBM RAG & Agentic AI')
        self.assertEqual(
            show.findtext('uniqueid'), 'child~spec-1'
        )
        self.assertEqual(show.findtext('plot'), 'Certificate <description> & details')
        self.assertEqual(show.findtext('tagline'), 'Build & ship agents')
        self.assertEqual(show.findtext('studio'), 'IBM')
        self.assertEqual(show.findtext('year'), '2026')

        season_one = ET.parse(
            os.path.join(show_dir, 'Season 01', 'season.nfo')
        ).getroot()
        self.assertEqual(season_one.findtext('seasonnumber'), '1')
        self.assertEqual(season_one.findtext('title'), 'Course One & More')
        self.assertEqual(season_one.findtext('plot'), 'Course one <description>')
        self.assertEqual(season_one.findtext('showtitle'), 'IBM RAG & Agentic AI')

        episode = ET.parse(
            os.path.join(show_dir, 'Season 01', 'S01E01 - Item One.nfo')
        ).getroot()
        self.assertEqual(episode.findtext('title'), 'Item <One>')
        self.assertEqual(episode.findtext('runtime'), '11')
        self.assertEqual(episode.findtext('uniqueid'), 'item-course-one-1')
        self.assertIn(
            'https://www.coursera.org/learn/course-one/lecture/item-one',
            episode.findtext('website'),
        )
        self.assertIn(
            'Module: Module <One> & More', [tag.text for tag in episode.findall('tag')]
        )
        self.assertIn(
            'Course: Course One & More', [tag.text for tag in episode.findall('tag')]
        )

        report = jellyfin.validate_library(show_dir, require_media=False)
        self.assertTrue(report['ok'], report['errors'])
        self.assertEqual(report['episode_count'], 4)
        self.assertEqual(report['media_count'], 0)
        self.assertEqual(len(report['seasons']), 2)

    def test_metadata_only_is_idempotent(self):
        first = self._export()
        self.assertEqual(first['jellyfin']['nfo']['written'], 7)
        second = self._export()
        self.assertEqual(second['jellyfin']['nfo']['written'], 0)
        self.assertEqual(second['jellyfin']['nfo']['unchanged'], 7)

    def test_full_export_records_profile_in_manifest(self):
        result = organizer.export_certificate_library(
            self.spec,
            os.path.join(self.root, 'FullLibrary'),
            certificate_payload=_certificate_payload(),
            profile_name='jellyfin',
            metadata_only=False,
            generate_nfo=True,
            download_artwork=False,
        )
        self.assertEqual(result['counts']['failures'], 0)
        payload = manifest.load(os.path.join(self.root, 'FullLibrary'))
        self.assertEqual(payload['profile'], 'jellyfin')
        self.assertEqual(len(payload['entries']), 4)

    def test_offline_run_never_downloads_artwork(self):
        result = self._export()
        artwork_report = result['jellyfin']['artwork']
        self.assertIsNone(artwork_report['poster'])
        self.assertIn('poster', artwork_report['missing'])
        self.assertFalse(any(name in ('poster.jpg', 'poster.png') for name in os.listdir(
            os.path.join(self.output, 'IBM RAG & Agentic AI')
        )))

    def test_missing_course_keeps_certificate_season_order(self):
        import shutil

        shutil.rmtree(os.path.join(self.spec, '01@course-one'))
        result = self._export()
        self.assertEqual(
            [item.episode.season for item in result['plan'].episodes], [2, 2]
        )
        self.assertTrue(
            any('course-one' in warning for warning in result['plan'].warnings)
        )
        show_dir = os.path.join(self.output, 'IBM RAG & Agentic AI')
        self.assertFalse(os.path.isdir(os.path.join(show_dir, 'Season 01')))
        self.assertTrue(os.path.isdir(os.path.join(show_dir, 'Season 02')))
        season_two = ET.parse(
            os.path.join(show_dir, 'Season 02', 'season.nfo')
        ).getroot()
        self.assertEqual(season_two.findtext('seasonnumber'), '2')


class CourseOrganizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        course = _course('course-one', 'Course One & More', 'Item <One>', 'Item Two')
        self.course = os.path.join(self.root, 'course-one')
        _write(
            os.path.join(self.course, '.cache', 'crawl.json'),
            json.dumps(course),
        )
        module_dir = os.path.join(self.course, '01@module-one', '01@lesson-one')
        for index, item in enumerate(course['modules'][0]['lessons'][0]['items'], start=1):
            _write(
                os.path.join(
                    module_dir,
                    '%02d@%s' % (index, item['slug']),
                    '01@.mp4',
                ),
                b'MEDIA-%d' % index,
            )
        self.output = os.path.join(self.root, 'Library')
        patchers = [
            mock.patch.object(organizer.validator, 'probe', side_effect=_probe),
            mock.patch.object(
                organizer.artwork, 'extract_thumbnail', return_value='kept'
            ),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_course_show_uses_real_titles_and_offline_artwork(self):
        with mock.patch.object(
            organizer.artwork, 'cache_remote_image', side_effect=_no_network
        ) as downloader:
            result = organizer.export_library(
                [self.course],
                self.output,
                profile_name='jellyfin',
                metadata_only=True,
                generate_nfo=True,
                download_artwork=False,
            )
        downloader.assert_not_called()
        self.assertEqual(result['counts']['episodes'], 2)
        show_dir = os.path.join(self.output, 'Course One & More')
        show = ET.parse(os.path.join(show_dir, 'tvshow.nfo')).getroot()
        self.assertEqual(show.findtext('title'), 'Course One & More')
        self.assertEqual(
            show.findtext('plot'), 'Course One & More description with <tags> & symbols'
        )
        self.assertEqual(show.findtext('studio'), 'IBM')

        season = ET.parse(
            os.path.join(show_dir, 'Season 01', 'season.nfo')
        ).getroot()
        self.assertEqual(season.findtext('title'), 'Module <One> & More')
        self.assertEqual(
            season.findtext('plot'), 'Module <description> & details'
        )
        self.assertEqual(season.findtext('showtitle'), 'Course One & More')
        episode = ET.parse(
            os.path.join(show_dir, 'Season 01', 'S01E01 - Item One.nfo')
        ).getroot()
        self.assertEqual(
            episode.findtext('website'),
            'https://www.coursera.org/learn/course-one/lecture/item-one',
        )
        self.assertTrue(
            jellyfin.validate_library(show_dir, require_media=False)['ok']
        )


class CertificateFetchTests(unittest.TestCase):
    def test_fetch_orders_courses_and_keeps_public_artwork_urls(self):
        spec = {
            'elements': [
                {
                    'id': 'spec-1',
                    'name': ' IBM RAG & Agentic AI ',
                    'slug': 'ibm-rag-and-agentic-ai',
                    'description': ' A tagline ',
                    'tagline': ' Build agents ',
                    'logo': 'https://images.example/logo.png',
                    'launchedAt': 1774891316221,
                    'partnerIds': ['348'],
                    'courseIds': ['c1', 'c2'],
                }
            ],
            'linked': {
                'partners.v1': [{'id': 348, 'name': ' IBM '}],
                'courses.v1': [
                    {'id': 'c1', 'name': ' First ', 'slug': 'first', 'description': ''},
                    {'id': 'c2', 'name': ' Second ', 'slug': 'second', 'description': 'd2'},
                ],
            },
        }
        course_payloads = {
            'first': {
                'elements': [
                    {
                        'description': ' first description ',
                        'brandingImage': 'https://images.example/first-200x50.jpg',
                        'promoPhoto': 'https://images.example/first-1200.jpg',
                    }
                ]
            },
            'second': {
                'elements': [
                    {
                        'description': '',
                        'brandingImage': 'https://images.example/second-200x50.jpg',
                        'promoPhoto': 'https://images.example/second-1200.jpg',
                    }
                ]
            },
        }

        def fake_get(sess, url):
            if 'onDemandSpecializations' in url:
                return spec
            for slug, payload in course_payloads.items():
                if '&slug=%s&' % slug in url:
                    return payload
            raise AssertionError('unexpected URL %s' % url)

        with mock.patch.object(certificate, 'login'), mock.patch.object(
            certificate.Crawler, '_get', side_effect=fake_get
        ):
            payload = certificate.fetch(
                'ibm-rag-and-agentic-ai', cookies_file='unused.txt'
            )

        self.assertEqual(payload['title'], 'IBM RAG & Agentic AI')
        self.assertEqual(payload['partner'], 'IBM')
        self.assertEqual(
            payload['premiered'],
            datetime.datetime.fromtimestamp(
                1774891316.221, datetime.timezone.utc
            ).date().isoformat(),
        )
        self.assertEqual([course['order'] for course in payload['courses']], [1, 2])
        self.assertEqual(
            [course['slug'] for course in payload['courses']], ['first', 'second']
        )
        self.assertEqual(
            payload['courses'][0]['poster_url'],
            'https://images.example/first-1200.jpg',
        )
        self.assertEqual(
            payload['courses'][0]['description'], 'first description'
        )
        self.assertEqual(payload['courses'][1]['description'], 'd2')

    def test_cache_roundtrip_contains_only_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            certificate.write_cache(tmp, _certificate_payload())
            loaded = certificate.load_cache(tmp)
            self.assertEqual(loaded['title'], ' IBM RAG & Agentic AI ')
            with open(certificate.cache_path(tmp), encoding='UTF-8') as ifs:
                text = ifs.read()
            self.assertNotIn('hmac', text.lower())
            self.assertNotIn('cookie', text.lower())

    def test_lesson_url_understands_case_insensitive_item_types(self):
        self.assertEqual(
            certificate.lesson_url('course-one', 'Lecture', 'item-one'),
            'https://www.coursera.org/learn/course-one/lecture/item-one',
        )
        self.assertEqual(
            certificate.lesson_url('course-one', 'StaffGraded', 'exam-1'),
            'https://www.coursera.org/learn/course-one/exam/exam-1',
        )
        self.assertEqual(
            certificate.lesson_url('course-one', 'Unknown', 'item-one'),
            'https://www.coursera.org/learn/course-one',
        )


if __name__ == '__main__':
    unittest.main()
