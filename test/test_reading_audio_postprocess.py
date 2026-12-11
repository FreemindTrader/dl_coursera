import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from dl_coursera import reading_audio as ra


class TestAlignmentConversion(unittest.TestCase):
    def test_untimed_word_is_kept_in_its_sentence(self):
        result = {
            'segments': [
                {
                    'start': 0,
                    'end': 30,
                    'text': 'unused',
                    'words': [
                        {'text': 'Hello', 'start': 0.0, 'end': 0.4},
                        {'text': 'world.', 'start': 0.5, 'end': 1.0},
                        {'text': 'unmatched', 'start': None, 'end': None},
                        {'text': 'Next', 'start': 2.0, 'end': 2.3},
                        {'text': 'sentence!', 'start': 2.4, 'end': 3.0},
                    ],
                }
            ]
        }
        segments, stats = ra.segments_from_alignment(
            result, duration=30, return_stats=True
        )
        self.assertEqual(
            segments,
            [
                {'start': 0.0, 'end': 1.0, 'text': 'Hello world.'},
                {
                    'start': 2.0,
                    'end': 3.0,
                    'text': 'unmatched Next sentence!',
                },
            ],
        )
        self.assertEqual(stats['source_words'], 5)
        self.assertEqual(stats['timed_words'], 4)
        self.assertEqual(stats['untimed_words'], 1)
        self.assertEqual(stats['partial_sentences'], 1)

    def test_low_confidence_acronym_is_preserved(self):
        result = {
            'segments': [
                {
                    'start': 0,
                    'end': 10,
                    'text': 'spelled text',
                    'words': [
                        {'word': 'Develop', 'start': 0.0, 'end': 0.3, 'score': 0.9},
                        {'word': 'Generative', 'start': 0.3, 'end': 0.7, 'score': 0.8},
                        {'word': 'AI', 'start': 0.7, 'end': 0.9, 'score': 0.42},
                        {'word': 'Applications.', 'start': 0.9, 'end': 1.4, 'score': 0.8},
                    ],
                }
            ]
        }
        segments = ra.segments_from_alignment(result, duration=10)
        self.assertEqual(len(segments), 1)
        self.assertEqual(
            segments[0]['text'], 'Develop Generative AI Applications.'
        )

    def test_unresolved_sentence_is_reported_without_timing(self):
        result = {
            'segments': [
                {
                    'start': 0,
                    'end': 20,
                    'text': '',
                    'words': [
                        {'word': 'Spoken', 'start': 0.0, 'end': 0.3, 'score': 0.9},
                        {'word': 'sentence.', 'start': 0.3, 'end': 0.8, 'score': 0.9},
                        {'word': '##', 'start': 9.0, 'end': 9.2, 'score': 0.05},
                        {'word': 'Objectives', 'start': 9.2, 'end': 9.5, 'score': 0.1},
                    ],
                }
            ]
        }
        segments, stats = ra.segments_from_alignment(
            result, duration=20, return_stats=True
        )
        self.assertEqual(
            [s['text'] for s in segments], ['Spoken sentence.']
        )
        self.assertEqual(len(stats['unresolved_sentences']), 1)
        self.assertIn('Objectives', stats['unresolved_sentences'][0]['text'])

    def test_segment_fallback_keeps_native_timing(self):
        result = {
            'segments': [
                {'start': 4.0, 'end': 5.5, 'text': 'Café — 你好', 'words': []}
            ]
        }
        segments = ra.segments_from_alignment(result, duration=10)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]['text'], 'Café — 你好')

    def test_long_sentence_splits_at_real_word_timings(self):
        words = []
        text_words = []
        for i in range(40):
            word = 'word%d' % i
            text_words.append(word)
            words.append(
                {
                    'word': word,
                    'start': i * 0.2,
                    'end': i * 0.2 + 0.18,
                    'score': 0.9,
                }
            )
        words[-1]['word'] = 'word39.'
        text_words[-1] = 'word39.'
        result = {'segments': [{'start': 0, 'end': 8, 'words': words}]}

        segments = ra.segments_from_alignment(result, duration=8)
        self.assertGreater(len(segments), 1)
        self.assertTrue(all(len(s['text']) <= ra._MAX_CUE_CHARS for s in segments))
        self.assertTrue(
            all(
                s['end'] - s['start'] <= ra._MAX_CUE_DURATION + 1e-9
                for s in segments
            )
        )
        self.assertEqual(
            ' '.join(s['text'] for s in segments),
            ' '.join(text_words),
        )
        for previous, current in zip(segments, segments[1:]):
            self.assertLessEqual(previous['end'], current['start'])

    def test_stats_report_coverage_and_cues(self):
        result = {
            'segments': [
                {
                    'start': 0,
                    'end': 10,
                    'words': [
                        {'word': 'Hello', 'start': 0.0, 'end': 0.4, 'score': 0.9},
                        {'word': 'world.', 'start': 0.5, 'end': 1.0, 'score': 0.9},
                    ],
                }
            ]
        }
        _, stats = ra.segments_from_alignment(
            result, duration=10, return_stats=True
        )
        self.assertEqual(stats['cues'], 1)
        self.assertEqual(stats['coverage'], 1.0)
        self.assertEqual(stats['aligned_sentences'], 1)
        self.assertAlmostEqual(stats['max_cue_duration'], 1.0, places=3)

    def test_normalize_sorts_and_rejects_overlaps(self):
        segments = [
            {'start': 5.0, 'end': 6.0, 'text': 'second'},
            {'start': 0.0, 'end': 1.0, 'text': 'first'},
            {'start': 0.5, 'end': 0.9, 'text': 'overlap'},
            {'start': 2.0, 'end': 2.0, 'text': 'zero length'},
        ]
        normalized = ra.normalize_segments(segments, duration=10)
        self.assertEqual([s['text'] for s in normalized], ['first', 'second'])


class TestSubtitleWriters(unittest.TestCase):
    def test_srt_and_ass_are_utf8_and_timed(self):
        segments = [
            {'start': 0.0, 'end': 1.234, 'text': 'Café — 你好'},
            {'start': 2.0, 'end': 3.0, 'text': 'Line one Line two'},
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            srt = ra.write_srt(segments, os.path.join(tmpdir, 'test.srt'))
            ass = ra.write_ass(segments, os.path.join(tmpdir, 'test.ass'))

            with open(srt, encoding='UTF-8') as ifs:
                srt_text = ifs.read()
            self.assertIn('00:00:00,000 --> 00:00:01,234', srt_text)
            self.assertIn('Café — 你好', srt_text)
            self.assertIn('Line one Line two', srt_text)

            with open(ass, encoding='UTF-8') as ifs:
                ass_text = ifs.read()
            self.assertIn('Dialogue: 0,0:00:00.00,0:00:01.23,Default', ass_text)
            self.assertIn('Line one Line two', ass_text)
            self.assertIn('ScriptType: v4.00+', ass_text)

    def test_long_cue_wraps_to_at_most_two_lines(self):
        text = ' '.join(['word'] * 30)
        segments = [{'start': 0.0, 'end': 5.0, 'text': text}]
        with tempfile.TemporaryDirectory() as tmpdir:
            srt = ra.write_srt(segments, os.path.join(tmpdir, 'long.srt'))
            ass = ra.write_ass(segments, os.path.join(tmpdir, 'long.ass'))
            with open(srt, encoding='UTF-8') as ifs:
                srt_blocks = [
                    block for block in ifs.read().strip().split('\n\n') if block
                ]
            with open(ass, encoding='UTF-8') as ifs:
                dialogue = [
                    line
                    for line in ifs.read().splitlines()
                    if line.startswith('Dialogue:')
                ][0]

        self.assertEqual(len(srt_blocks), 1)
        srt_lines = srt_blocks[0].splitlines()[2:]
        self.assertEqual(len(srt_lines), 2)
        self.assertEqual(' '.join(srt_lines), text)

        self.assertIn('\\N', dialogue)
        self.assertEqual(dialogue.count('\\N'), 1)
        rendered = dialogue.rsplit(',,', 1)[-1].replace('\\N', ' ')
        self.assertEqual(rendered, text)


class TestWhisperXIntegration(unittest.TestCase):
    def _fake_whisperx(self, seen):
        module = types.ModuleType('whisperx')

        def load_align_model(**kwargs):
            seen['model_kwargs'] = kwargs
            return 'model', {'language': kwargs['language_code']}

        def align(segments, model, metadata, audio, device, **kwargs):
            seen['segments'] = segments
            seen['device'] = device
            seen['align_kwargs'] = kwargs
            return {
                'segments': [
                    {
                        'start': 0,
                        'end': 10,
                        'text': 'replaced by alignment words',
                        'words': [
                            {'text': 'Hello', 'start': 0.1, 'end': 0.5},
                            {'text': 'there.', 'start': 0.6, 'end': 1.0},
                        ],
                    }
                ]
            }

        module.load_align_model = load_align_model
        module.load_audio = lambda path: ['audio']
        module.align = align
        return module

    def test_align_transcript_uses_existing_text_without_transcribing(self):
        seen = {}
        with patch.dict(sys.modules, {'whisperx': self._fake_whisperx(seen)}), patch.object(
            ra, 'probe_audio', return_value={'duration': 10.0, 'codec': 'mp3'}
        ), patch.object(ra, 'resolve_device', return_value='cpu'):
            segments = ra.align_transcript('audio.mp3', '  Hello   there.  ')

        self.assertEqual(seen['model_kwargs']['language_code'], 'en')
        self.assertEqual(seen['device'], 'cpu')
        self.assertEqual(seen['segments'][0]['text'], 'Hello there.')
        self.assertEqual(seen['segments'][0]['end'], 10.0)
        self.assertEqual(segments, [{'start': 0.1, 'end': 1.0, 'text': 'Hello there.'}])

    def test_missing_whisperx_reports_optional_dependency(self):
        with patch.dict(sys.modules, {'whisperx': None}):
            with self.assertRaisesRegex(RuntimeError, 'requires WhisperX'):
                ra.align_transcript('audio.mp3', 'Hello')

    def test_empty_text_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'empty reading text'):
            ra.align_transcript('audio.mp3', '   ')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg not on PATH')
class TestMp4Packaging(unittest.TestCase):
    def test_command_uses_h264_and_no_subtitle_filter(self):
        with patch.object(
            ra, 'probe_audio', return_value={'duration': 2.0, 'codec': 'mp3'}
        ), patch.object(ra, '_run') as run:
            ra.create_mp4('audio.mp3', 'out.mp4')

        cmd = run.call_args[0][0]
        self.assertIn('libx264', cmd)
        self.assertTrue(any('640x360' in arg for arg in cmd))
        self.assertIn('copy', cmd)
        self.assertNotIn('aac', cmd)
        self.assertNotIn('-vf', cmd)
        self.assertNotIn('subtitles', cmd)
        self.assertIn('-shortest', cmd)

    def test_aac_audio_is_stream_copied(self):
        with patch.object(
            ra, 'probe_audio', return_value={'duration': 2.0, 'codec': 'aac'}
        ), patch.object(ra, '_run') as run:
            ra.create_mp4('audio.m4a', 'out.mp4')

        cmd = run.call_args[0][0]
        self.assertIn('copy', cmd)
        self.assertNotIn('aac', cmd)

    def test_copy_failure_falls_back_to_aac(self):
        with patch.object(
            ra, 'probe_audio', return_value={'duration': 2.0, 'codec': 'mp3'}
        ), patch.object(
            ra,
            '_run',
            side_effect=[subprocess.CalledProcessError(1, 'ffmpeg'), None],
        ) as run:
            ra.create_mp4('audio.mp3', 'out.mp4')

        self.assertEqual(run.call_count, 2)
        second = run.call_args_list[1][0][0]
        self.assertIn('aac', second)
        self.assertIn('128k', second)

    def test_real_mp4_matches_audio_duration(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            audio = os.path.join(tmpdir, 'tone.mp3')
            output = os.path.join(tmpdir, 'tone.mp4')
            subprocess.run(
                [
                    'ffmpeg',
                    '-y',
                    '-hide_banner',
                    '-loglevel',
                    'error',
                    '-f',
                    'lavfi',
                    '-i',
                    'sine=frequency=440:duration=1',
                    '-c:a',
                    'libmp3lame',
                    '-q:a',
                    '9',
                    audio,
                ],
                check=True,
            )

            ra.create_mp4(audio, output)
            probe = subprocess.run(
                [
                    'ffprobe',
                    '-v',
                    'error',
                    '-show_entries',
                    'format=duration:stream=codec_type,codec_name,duration',
                    '-of',
                    'json',
                    output,
                ],
                check=True,
                stdout=subprocess.PIPE,
                text=True,
            )
            data = json.loads(probe.stdout)
            types = {s['codec_type'] for s in data['streams']}
            self.assertIn('audio', types)
            self.assertIn('video', types)
            self.assertNotIn('subtitle', types)

            audio_stream = [
                s for s in data['streams'] if s['codec_type'] == 'audio'
            ][0]
            self.assertEqual(audio_stream['codec_name'], 'mp3')
            container = float(data['format']['duration'])
            self.assertAlmostEqual(container, 1.0, delta=0.05)


if __name__ == '__main__':
    unittest.main()
