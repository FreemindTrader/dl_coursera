import os
import tempfile
import unittest

from dl_coursera.media_export import naming, subtitles


class NamingTests(unittest.TestCase):
    def test_sanitize_removes_windows_invalid_characters(self):
        self.assertEqual(
            naming.sanitize_component('Course: Overview? *Part 1*'),
            'Course Overview Part 1',
        )

    def test_sanitize_handles_reserved_names_and_trailing_dots(self):
        self.assertEqual(naming.sanitize_component('CON'), '_CON')
        self.assertEqual(naming.sanitize_component('Lesson. '), 'Lesson')
        self.assertEqual(naming.sanitize_component('   '), 'Untitled')

    def test_episode_title_keeps_prefix_and_extension_when_truncated(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            title = '生成式人工智能' * 80
            leaf = naming.episode_title(1, 2, title, '.mp4', tmpdir)
            self.assertTrue(leaf.startswith('S01E02 - '))
            self.assertTrue(leaf.endswith('.mp4'))
            self.assertLessEqual(naming.byte_len(leaf), 255)
            self.assertIn('...', leaf)

    def test_unique_leaf_is_deterministic_and_case_insensitive(self):
        used = set()
        self.assertEqual(naming.unique_leaf('out', 'Episode.mp4', used), 'Episode.mp4')
        self.assertEqual(
            naming.unique_leaf('out', 'episode.MP4', used), 'episode (2).MP4'
        )
        self.assertEqual(
            naming.unique_leaf('out', 'Episode.mp4', used), 'Episode (3).mp4'
        )

    def test_humanize_slug_strips_downloader_prefix(self):
        self.assertEqual(
            naming.humanize_slug('03@intro-to-generative-ai'),
            'Intro To Generative Ai',
        )


class SubtitleTests(unittest.TestCase):
    def _touch(self, directory, name):
        path = os.path.join(directory, name)
        with open(path, 'w', encoding='UTF-8') as ofs:
            ofs.write('1\n00:00:00,000 --> 00:00:01,000\nhello\n')
        return path

    def test_discovers_default_and_language_variants(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = os.path.join(tmpdir, '01@.mp4')
            self._touch(tmpdir, '01@.mp4')
            self._touch(tmpdir, '01@.srt')
            self._touch(tmpdir, '01@.en.srt')
            self._touch(tmpdir, '01@.ass')
            self._touch(tmpdir, 'other.srt')

            found = subtitles.discover(media)
            keys = {(item.format, item.language) for item in found}
            self.assertEqual(
                keys,
                {('srt', None), ('srt', 'en'), ('ass', None)},
            )

    def test_reads_language_suffix_from_reading_style_names(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = self._touch(tmpdir, '01@course-overview.mp4')
            self._touch(tmpdir, '01@course-overview.zh-CN.srt')
            found = subtitles.discover(media)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].language, 'zh-cn')
            self.assertEqual(found[0].mux_language, 'zho')

    def test_external_leaf_matches_episode_basename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = self._touch(tmpdir, '01@.mp4')
            self._touch(tmpdir, '01@.srt')
            self._touch(tmpdir, '01@.en.srt')
            found = {(item.format, item.language): item for item in subtitles.discover(media)}
            self.assertEqual(
                subtitles.external_leaf(1, 1, 'Intro', found[('srt', None)], tmpdir),
                'S01E01 - Intro.srt',
            )
            self.assertEqual(
                subtitles.external_leaf(1, 1, 'Intro', found[('srt', 'en')], tmpdir),
                'S01E01 - Intro.en.srt',
            )


if __name__ == '__main__':
    unittest.main()
