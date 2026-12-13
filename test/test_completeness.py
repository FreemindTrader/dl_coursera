import json
import os
import subprocess
import sys
import tempfile
import unittest

from dl_coursera.completeness import (
    _has_asset,
    _missing_cached_assets,
    cached_inventory,
    verify_and_report,
    verify_course,
)
from dl_coursera.lib.misc import safe_component
from dl_coursera_run import _rewrite_asset_references

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, 'dl_coursera_run.py')


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = 'wb' if isinstance(data, bytes) else 'w'
    kwargs = {} if isinstance(data, bytes) else {'encoding': 'UTF-8'}
    with open(path, mode, **kwargs) as ofs:
        ofs.write(data)


def _metadata(*, include_gaps):
    items = [
        {
            'type': 'Lecture',
            'id': 'lecture-1',
            'name': 'Intro',
            'slug': 'intro',
            'assets': [],
        },
        {
            'type': 'Supplement',
            'id': 'supplement-1',
            'name': 'Reading',
            'slug': 'reading',
            'items': [
                {
                    'type': 'CML',
                    'assets': [{'name': 'my chart.png', 'url': 'https://x/1'}],
                    'html': '<img src="my%20chart.png">',
                }
            ],
        },
    ]
    skipped = []
    if include_gaps:
        items.append(
            {
                'type': 'Supplement',
                'id': 'supplement-2',
                'name': 'Broken reading',
                'slug': 'partial',
                'items': [
                    {
                        'type': 'CML',
                        'assets': [{'name': 'missing.png', 'url': 'https://x/2'}],
                        'html': '<p>text</p>',
                    }
                ],
            }
        )
        items.append(
            {
                'type': 'Supplement',
                'id': 'supplement-3',
                'name': 'Never downloaded',
                'slug': 'absent',
                'items': [],
            }
        )
        context = {
            'module_id': 'module-1',
            'module_slug': 'week-one',
            'module_title': 'Week One',
            'module_index': 0,
            'lesson_id': 'lesson-1',
            'lesson_slug': 'lesson-a',
            'lesson_title': 'Lesson A',
            'lesson_index': 0,
        }
        skipped = [
            dict(
                context,
                id='lab-1',
                type='ungradedLti',
                title='Cloud lab',
                slug='cloud-lab',
                reason='external LTI lab',
                locked=False,
                position=3,
            ),
            dict(
                context,
                id='quiz-1',
                type='staffGraded',
                title='Graded quiz',
                slug='graded-quiz',
                reason='quiz was not crawled or downloaded (use --quiz)',
                locked=False,
                position=4,
            ),
            dict(
                context,
                id='locked-1',
                type='lecture',
                title='Locked video',
                slug='locked-video',
                reason='item is locked for this account',
                locked=True,
                position=5,
            ),
            dict(
                context,
                id='coach-1',
                type='coach',
                title='Coach item',
                slug='coach-item',
                reason='coach item type is not handled',
                locked=False,
                position=6,
            ),
        ]
    return {
        'type': 'Course',
        'id': 'course-1',
        'name': 'Demo Course',
        'slug': 'demo-course',
        'modules': [
            {
                'type': 'Module',
                'id': 'module-1',
                'name': 'Week One',
                'slug': 'week-one',
                'lessons': [
                    {
                        'type': 'Lesson',
                        'id': 'lesson-1',
                        'name': 'Lesson A',
                        'slug': 'lesson-a',
                        'items': items,
                    }
                ],
            }
        ],
        'references': [],
        'workspaces': [],
        'skippedItems': skipped,
    }


def build_course(root, *, include_gaps=True):
    course = os.path.join(root, 'demo-course')
    _write(
        os.path.join(course, '.cache', 'crawl.json'),
        json.dumps(_metadata(include_gaps=include_gaps)),
    )
    _write(
        os.path.join(course, '01@week-one', '01@lesson-a', '01@intro', '01@.mp4'),
        b'MEDIA',
    )
    reading = os.path.join(course, '01@week-one', '01@lesson-a', '01@reading')
    _write(os.path.join(reading, '01@reading.mp3'), b'MP3')
    _write(os.path.join(reading, 'my chart.png'), b'PNG')
    _write(
        os.path.join(reading, '01@reading.html'),
        '<html><body><img src="my%20chart.png">'
        '<audio src="01@reading.mp3"></audio>'
        '<table><tr><td>1</td></tr></table>'
        '<ul><li>a</li></ul><pre>code</pre>'
        '<a href="https://example.test">external</a></body></html>',
    )
    if include_gaps:
        partial = os.path.join(
            course, '01@week-one', '01@lesson-a', '01@partial'
        )
        _write(os.path.join(partial, '01@partial.html'), '<p>text</p>')
    return course


class CachedInventoryTests(unittest.TestCase):
    def test_skipped_items_keep_context_and_lock_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            course = build_course(tmp)
            inventory = cached_inventory(course)
            by_id = {item.id: item for item in inventory.items}
            self.assertEqual(by_id['lab-1'].type, 'ungradedLti')
            self.assertEqual(by_id['lab-1'].lesson_title, 'Lesson A')
            self.assertFalse(by_id['lab-1'].locked)
            self.assertTrue(by_id['locked-1'].locked)
            self.assertEqual(by_id['quiz-1'].module_slug, 'week-one')
            self.assertEqual(
                [item.position for item in inventory.items], sorted(
                    item.position for item in inventory.items
                )
            )

    def test_missing_cache_returns_empty_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            inventory = cached_inventory(os.path.join(tmp, 'unknown-course'))
            self.assertEqual(inventory.items, [])
            self.assertEqual(inventory.source, 'cache')

    def test_cached_quiz_keeps_its_content_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            course = build_course(tmp)
            path = os.path.join(course, '.cache', 'crawl.json')
            with open(path, encoding='UTF-8') as ifs:
                payload = json.load(ifs)
            payload['modules'][0]['lessons'][0]['items'].append(
                {
                    'type': 'Quiz',
                    'id': 'quiz-2',
                    'name': 'Practice quiz',
                    'slug': 'practice-quiz',
                    'items': [],
                    'contentType': 'ungradedAssignment',
                }
            )
            with open(path, 'w', encoding='UTF-8') as ofs:
                json.dump(payload, ofs)
            inventory = cached_inventory(course)
            by_id = {item.id: item for item in inventory.items}
            self.assertEqual(by_id['quiz-2'].type, 'ungradedAssignment')


class VerifyCourseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.course = build_course(self.tmp.name)
        self.inventory = cached_inventory(self.course)
        self.report = verify_course(self.course, self.inventory)
        self.by_id = {entry['id']: entry for entry in self.report['items']}

    def test_statuses_are_classified_per_item(self):
        self.assertEqual(self.by_id['lecture-1']['download_status'], 'COMPLETE')
        self.assertEqual(self.by_id['supplement-1']['download_status'], 'COMPLETE')
        self.assertEqual(self.by_id['supplement-2']['download_status'], 'PARTIAL')
        self.assertEqual(self.by_id['supplement-3']['download_status'], 'MISSING')
        self.assertEqual(self.by_id['lab-1']['download_status'], 'ACCESS-RESTRICTED')
        self.assertEqual(self.by_id['locked-1']['download_status'], 'ACCESS-RESTRICTED')
        self.assertEqual(self.by_id['quiz-1']['download_status'], 'UNSUPPORTED')
        self.assertEqual(self.by_id['coach-1']['download_status'], 'UNSUPPORTED')

    def test_missing_assets_are_reported_explicitly(self):
        self.assertEqual(self.by_id['supplement-2']['missing_assets'], ['missing.png'])
        self.assertIn(
            'missing local asset', self.by_id['supplement-2']['failure_reason']
        )
        self.assertEqual(self.by_id['supplement-1']['missing_assets'], [])

    def test_text_images_tables_lists_and_code_are_counted(self):
        content = self.by_id['supplement-1']['content']
        self.assertGreater(content['text_chars'], 0)
        self.assertEqual(content['images'], 1)
        self.assertEqual(content['tables'], 1)
        self.assertEqual(content['lists'], 1)
        self.assertGreaterEqual(content['code_blocks'], 1)
        self.assertEqual(content['local_refs'], 2)

    def test_report_totals_and_completeness_flag(self):
        self.assertEqual(self.report['total_items'], 8)
        self.assertEqual(self.report['totals']['COMPLETE'], 2)
        self.assertEqual(self.report['totals']['PARTIAL'], 1)
        self.assertEqual(self.report['totals']['MISSING'], 1)
        self.assertEqual(self.report['totals']['UNSUPPORTED'], 2)
        self.assertEqual(self.report['totals']['ACCESS-RESTRICTED'], 2)
        self.assertFalse(self.report['complete'])
        self.assertEqual(len(self.report['missing']), 2)

    def test_unsupported_items_keep_title_type_and_reason(self):
        self.assertEqual(self.by_id['lab-1']['title'], 'Cloud lab')
        self.assertEqual(self.by_id['lab-1']['type'], 'ungradedLti')
        self.assertIn('LTI', self.by_id['lab-1']['failure_reason'])
        self.assertEqual(self.by_id['quiz-1']['type'], 'staffGraded')
        self.assertIn('--quiz', self.by_id['quiz-1']['failure_reason'])
        self.assertEqual(self.by_id['locked-1']['online_available'], False)


class VerifyAndReportTests(unittest.TestCase):
    def test_report_json_is_written_and_gaps_return_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            course = build_course(tmp)
            path = os.path.join(course, 'completeness-report.json')
            report, code = verify_and_report(
                course, report_path=path, print_summary=False
            )
            self.assertEqual(code, 1)
            self.assertTrue(os.path.isfile(path))
            with open(path, encoding='UTF-8') as ifs:
                loaded = json.load(ifs)
            self.assertEqual(loaded['total_items'], report['total_items'])
            self.assertEqual(loaded['course']['title'], 'Demo Course')

    def test_complete_course_returns_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            course = build_course(tmp, include_gaps=False)
            report, code = verify_and_report(course, print_summary=False)
            self.assertEqual(code, 0)
            self.assertTrue(report['complete'])
            self.assertEqual(report['totals']['COMPLETE'], 2)


class VerifyOnlyCliTests(unittest.TestCase):
    def test_verify_only_writes_report_and_exits_nonzero_on_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_course(tmp)
            report = os.path.join(tmp, 'report.json')
            completed = subprocess.run(
                [
                    sys.executable,
                    SCRIPT,
                    '--verify-only',
                    '--outdir',
                    tmp,
                    '--completeness-report',
                    report,
                    'demo-course',
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            self.assertIn('partial=1', completed.stdout)
            self.assertTrue(os.path.isfile(report))

    def test_verify_only_writes_default_report_next_to_the_course(self):
        with tempfile.TemporaryDirectory() as tmp:
            course = build_course(tmp, include_gaps=False)
            completed = subprocess.run(
                [
                    sys.executable,
                    SCRIPT,
                    '--verify-only',
                    '--outdir',
                    tmp,
                    'demo-course',
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(
                os.path.isfile(os.path.join(course, 'completeness-report.json'))
            )

    def test_verify_only_exits_zero_without_cookies_when_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_course(tmp, include_gaps=False)
            report = os.path.join(tmp, 'report.json')
            completed = subprocess.run(
                [
                    sys.executable,
                    SCRIPT,
                    '--verify-only',
                    '--outdir',
                    tmp,
                    '--completeness-report',
                    report,
                    'demo-course',
                ],
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn('complete=2', completed.stdout)


class SpecAuditTests(unittest.TestCase):
    def test_spec_audit_uses_spec_cache_and_skips_non_course_dirs(self):
        import shutil

        from dl_coursera_run import _audit_course_dirs

        with tempfile.TemporaryDirectory() as tmp:
            spec = os.path.join(tmp, 'spec')
            course_one = build_course(spec, include_gaps=False)
            target_one = os.path.join(spec, '01@demo-course')
            os.replace(course_one, target_one)
            shutil.rmtree(os.path.join(target_one, '.cache'))

            payload_one = _metadata(include_gaps=False)
            payload_two = _metadata(include_gaps=False)
            payload_two.update(
                {
                    'id': 'course-2',
                    'name': 'Second Course',
                    'slug': 'second-course',
                }
            )
            _write(
                os.path.join(spec, '.cache', 'crawl.json'),
                json.dumps(
                    {
                        'type': 'Spec',
                        'id': 'spec-1',
                        'name': 'Spec',
                        'slug': 'spec',
                        'courses': [payload_one, payload_two],
                    }
                ),
            )

            target_two = os.path.join(spec, '02@second-course')
            _write(
                os.path.join(
                    target_two, '01@week-one', '01@lesson-a', '01@intro', '01@.mp4'
                ),
                b'MEDIA',
            )
            reading = os.path.join(
                target_two, '01@week-one', '01@lesson-a', '01@reading'
            )
            _write(os.path.join(reading, '01@reading.mp3'), b'MP3')
            _write(os.path.join(reading, 'my chart.png'), b'PNG')
            _write(
                os.path.join(reading, '01@reading.html'),
                '<html><body><img src="my%20chart.png">'
                '<audio src="01@reading.mp3"></audio></body></html>',
            )
            _write(os.path.join(spec, 'resource', 'jquery.js'), '// jquery')

            code = _audit_course_dirs(spec, is_spec=True)
            self.assertEqual(code, 0)

            with open(
                os.path.join(target_one, 'completeness-report.json'),
                encoding='UTF-8',
            ) as ifs:
                report_one = json.load(ifs)
            self.assertEqual(report_one['course']['title'], 'Demo Course')
            self.assertEqual(report_one['total_items'], 2)
            self.assertTrue(report_one['complete'])

            with open(
                os.path.join(target_two, 'completeness-report.json'),
                encoding='UTF-8',
            ) as ifs:
                report_two = json.load(ifs)
            self.assertEqual(report_two['course']['title'], 'Second Course')
            self.assertEqual(report_two['total_items'], 2)
            self.assertTrue(report_two['complete'])

            self.assertFalse(
                os.path.exists(
                    os.path.join(spec, 'resource', 'completeness-report.json')
                )
            )


class DuplicateSlugAndLinkTests(unittest.TestCase):
    """Slug collisions and cross-page links must not inflate the gap report."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.course = os.path.join(self.tmp.name, 'collision-course')
        payload = {
            'type': 'Course',
            'id': 'course-collision',
            'name': 'Collision Course',
            'slug': 'collision-course',
            'modules': [
                {
                    'type': 'Module',
                    'id': 'module-1',
                    'name': 'Week One',
                    'slug': 'week-one',
                    'lessons': [
                        {
                            'type': 'Lesson',
                            'id': 'lesson-1',
                            'name': 'Evaluation metrics',
                            'slug': 'evaluation-metrics',
                            'items': [
                                {
                                    'type': 'Supplement',
                                    'id': 'reading-1',
                                    'name': 'Evaluation Metrics',
                                    'slug': 'evaluation-metrics',
                                    'items': [{'type': 'CML', 'html': '<p>Reading</p>'}],
                                },
                                {
                                    'type': 'Lecture',
                                    'id': 'lecture-1',
                                    'name': 'Evaluation Metrics',
                                    'slug': 'evaluation-metrics',
                                    'videos': [{'url_video': 'https://example.test/v.mp4'}],
                                },
                            ],
                        }
                    ],
                }
            ],
            'skippedItems': [],
        }
        _write(
            os.path.join(self.course, '.cache', 'crawl.json'),
            json.dumps(payload),
        )
        item_root = os.path.join(self.course, '01@week-one', '01@evaluation-metrics')
        _write(
            os.path.join(
                item_root,
                '01@evaluation-metrics',
                '01@evaluation-metrics.html',
            ),
            '<html><body><p>Reading</p>'
            '<a href="references.html#smote">SMOTE</a>'
            '<a href="other-page.html">Other page</a></body></html>',
        )
        _write(os.path.join(item_root, '02@evaluation-metrics', '01@.mp4'), b'MP4')

    def test_repeated_slug_audits_each_downloaded_directory(self):
        report = verify_course(self.course, cached_inventory(self.course))
        statuses = {entry['id']: entry['download_status'] for entry in report['items']}
        self.assertEqual(statuses['reading-1'], 'COMPLETE')
        self.assertEqual(statuses['lecture-1'], 'COMPLETE')
        self.assertTrue(report['complete'])

    def test_cross_page_links_are_not_treated_as_missing_assets(self):
        report = verify_course(self.course, cached_inventory(self.course))
        by_id = {entry['id']: entry for entry in report['items']}
        self.assertEqual(by_id['reading-1']['missing_assets'], [])
        self.assertEqual(by_id['reading-1']['content']['local_refs'], 0)


class AssetRewriteTests(unittest.TestCase):
    def test_stale_signed_reference_is_repaired_to_shortened_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            item = os.path.join(tmp, 'course', '01@lesson', '01@item')
            original = 'A' * 260 + '_expiry=1737504000000&hmac=abc'
            shortened = safe_component(original)
            stale = 'B' * 200 + '_expiry%3D1737504000000%26hmac%3Dabc'
            _write(
                os.path.join(item, '.filename-map.json'),
                json.dumps({original: shortened}),
            )
            html = os.path.join(item, '01@item.html')
            _write(html, '<html><img src="%s"></html>' % stale)
            _rewrite_asset_references(tmp, 'course')
            with open(html, encoding='utf-8') as ifs:
                updated = ifs.read()
            self.assertIn(shortened, updated)
            self.assertNotIn(stale, updated)


class ShortenedAssetTests(unittest.TestCase):
    def test_filename_map_marks_shortened_asset_as_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = 'A' * 260 + '_expiry=1737504000000&hmac=abc'
            shortened = safe_component(original)
            _write(os.path.join(tmp, shortened), b'PNG')
            _write(
                os.path.join(tmp, '.filename-map.json'),
                json.dumps({original: shortened}),
            )
            encoded = original.replace('=', '%3D').replace('&', '%26')
            self.assertTrue(_has_asset(tmp, original))
            self.assertTrue(_has_asset(tmp, encoded))
            self.assertEqual(
                _missing_cached_assets(tmp, {'assets': [original, encoded]}), []
            )


if __name__ == '__main__':
    unittest.main()
