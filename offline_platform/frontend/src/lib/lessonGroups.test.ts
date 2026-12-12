import { describe, expect, it } from 'vitest';
import type { Lesson } from '../api';
import { groupLessons } from './lessonGroups';

function lesson(id: number, group_title: string): Lesson {
  return {
    id,
    module_id: 1,
    title: `Item ${id}`,
    group_title,
    lesson_type: 'reading',
    position: id,
    duration: null,
    available: true,
    has_subtitles: false,
    progress: { completed: false, position_seconds: 0, updated_at: null },
    resources: [],
  };
}

describe('groupLessons', () => {
  it('groups consecutive items under the same Coursera lesson', () => {
    const groups = groupLessons([
      lesson(1, 'Welcome'),
      lesson(2, 'Welcome'),
      lesson(3, 'Module Review'),
      lesson(4, ''),
      lesson(5, ''),
    ]);
    expect(groups.map((group) => group.title)).toEqual(['Welcome', 'Module Review', '']);
    expect(groups.map((group) => group.lessons.length)).toEqual([2, 1, 2]);
  });

  it('does not merge the same title when it is not consecutive', () => {
    const groups = groupLessons([lesson(1, 'A'), lesson(2, 'B'), lesson(3, 'A')]);
    expect(groups).toHaveLength(3);
  });
});
