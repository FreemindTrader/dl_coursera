import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from dl_coursera.media_export import muxer, subtitles, validator


class MuxerCommandTests(unittest.TestCase):
    def setUp(self):
        self.subs = [
            subtitles.Subtitle('a.srt', 'srt', 'en'),
            subtitles.Subtitle('b.ass', 'ass', None),
        ]

    def test_ffmpeg_command_stream_copies_and_maps_every_subtitle(self):
        command = muxer.build_ffmpeg_command('ffmpeg', 'video.mp4', self.subs, 'out.mkv')
        self.assertIn('-c', command)
        self.assertIn('copy', command)
        self.assertNotIn('-vf', command)
        self.assertNotIn('subtitles', ' '.join(command))
        self.assertEqual(command.count('-map'), 3)
        self.assertIn('language=eng', command)
        self.assertIn('language=und', command)
        self.assertIn('default', command)
        self.assertEqual(command[-3], '-f')
        self.assertEqual(command[-2], 'matroska')
        self.assertTrue(command[-1].endswith('out.mkv'))

    def test_ffmpeg_command_converts_vtt_only(self):
        subs = [subtitles.Subtitle('a.vtt', 'vtt', 'en')]
        command = muxer.build_ffmpeg_command('ffmpeg', 'v.mp4', subs, 'out.mkv')
        self.assertIn('-c:s:0', command)
        self.assertIn('srt', command)

    def test_mkvmerge_command_sets_language_title_and_default(self):
        command = muxer.build_mkvmerge_command('mkvmerge', 'v.mp4', self.subs, 'o.mkv')
        self.assertEqual(command[0], 'mkvmerge')
        self.assertIn('--language', command)
        self.assertIn('0:eng', command)
        self.assertIn('0:und', command)
        self.assertIn('--default-track-flag', command)
        self.assertIn('0:1', command)
        self.assertIn('0:0', command)


class MuxTests(unittest.TestCase):
    def _write(self, path, text='data'):
        with open(path, 'w', encoding='UTF-8') as ofs:
            ofs.write(text)

    def test_mux_uses_ffmpeg_fallback_and_atomic_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = os.path.join(tmpdir, 'v.mp4')
            sub = os.path.join(tmpdir, 'a.srt')
            self._write(media)
            self._write(sub)
            output = os.path.join(tmpdir, 'out.mkv')
            item = subtitles.Subtitle(sub, 'srt', 'en')

            def fake_run(command, timeout=3600):
                with open(command[-1], 'w', encoding='UTF-8') as ofs:
                    ofs.write('muxed')

            with mock.patch.object(muxer, 'find_mkvmerge', return_value=None), \
                 mock.patch.object(muxer, 'find_ffmpeg', return_value='ffmpeg'), \
                 mock.patch.object(muxer, '_run', side_effect=fake_run):
                result = muxer.mux(media, [item], output)

            self.assertEqual(result['tool'], 'ffmpeg')
            with open(output, encoding='UTF-8') as ifs:
                self.assertEqual(ifs.read(), 'muxed')
            self.assertFalse(os.path.exists(output + '.part.mkv'))

    def test_mux_falls_back_when_mkvmerge_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = os.path.join(tmpdir, 'v.mp4')
            sub = os.path.join(tmpdir, 'a.srt')
            self._write(media)
            self._write(sub)
            output = os.path.join(tmpdir, 'out.mkv')
            item = subtitles.Subtitle(sub, 'srt', 'en')
            calls = []

            def fake_run(command, timeout=3600):
                calls.append(command)
                if 'mkvmerge' in os.path.basename(command[0]).lower():
                    raise muxer.MuxError('mkvmerge failed')
                with open(command[-1], 'w', encoding='UTF-8') as ofs:
                    ofs.write('ffmpeg')

            with mock.patch.object(muxer, 'find_mkvmerge', return_value='mkvmerge'), \
                 mock.patch.object(muxer, 'find_ffmpeg', return_value='ffmpeg'), \
                 mock.patch.object(muxer, '_run', side_effect=fake_run):
                result = muxer.mux(media, [item], output)

            self.assertEqual(result['tool'], 'ffmpeg')
            self.assertEqual(len(calls), 2)
            self.assertTrue(os.path.isfile(output))

    def test_real_ffmpeg_mux_preserves_language_metadata(self):
        if not shutil.which('ffmpeg'):
            self.skipTest('ffmpeg is not available')
        with tempfile.TemporaryDirectory() as tmpdir:
            media = os.path.join(tmpdir, 'v.mp4')
            sub = os.path.join(tmpdir, 'a.en.srt')
            subprocess.run(
                [
                    'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
                    '-f', 'lavfi', '-i', 'color=c=black:s=160x90:r=5',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1',
                    '-t', '1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', media,
                ],
                check=True,
            )
            self._write(
                sub,
                '1\n00:00:00,000 --> 00:00:00,800\nhello\n',
            )
            item = subtitles.Subtitle(sub, 'srt', 'en')
            output = os.path.join(tmpdir, 'out.mkv')
            with mock.patch.object(muxer, 'find_mkvmerge', return_value=None), \
                 mock.patch.object(muxer, 'find_ffmpeg', return_value='ffmpeg'):
                result = muxer.mux(media, [item], output)

            self.assertEqual(result['tool'], 'ffmpeg')
            info = validator.probe(output)
            languages = {
                stream['language']
                for stream in info['streams']
                if stream['type'] == 'subtitle'
            }
            self.assertIn('eng', languages)

    def test_mux_requires_a_tool(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            media = os.path.join(tmpdir, 'v.mp4')
            sub = os.path.join(tmpdir, 'a.srt')
            self._write(media)
            self._write(sub)
            item = subtitles.Subtitle(sub, 'srt', 'en')
            with mock.patch.object(muxer, 'find_mkvmerge', return_value=None), \
                 mock.patch.object(muxer, 'find_ffmpeg', return_value=None):
                with self.assertRaises(muxer.MuxError):
                    muxer.mux(media, [item], os.path.join(tmpdir, 'o.mkv'))


if __name__ == '__main__':
    unittest.main()
