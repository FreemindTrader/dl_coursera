import { describe, expect, it } from 'vitest';
import { parseVtt } from './players';

describe('parseVtt', () => {
  it('parses cues with timestamps and strips markup', () => {
    const body = [
      'WEBVTT',
      '',
      '1',
      '00:00:01.000 --> 00:00:03.500',
      '<c>Hello</c> world',
      '',
      '2',
      '00:01:00.000 --> 00:01:05.000',
      'Second line',
    ].join('\n');
    const cues = parseVtt(body);
    expect(cues).toHaveLength(2);
    expect(cues[0]).toMatchObject({ start: 1, end: 3.5, text: 'Hello world' });
    expect(cues[1].start).toBe(60);
  });

  it('handles hours and comma decimals', () => {
    const cues = parseVtt('01:02:03,500 --> 01:02:04,000\ntext');
    expect(cues[0].start).toBe(3723.5);
  });

  it('ignores blocks without timing lines', () => {
    expect(parseVtt('WEBVTT\n\nnoise')).toEqual([]);
  });
});
