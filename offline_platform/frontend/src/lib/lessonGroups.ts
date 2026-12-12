import type { Lesson } from '../api';

export type LessonGroup = {
  title: string;
  lessons: Lesson[];
};

/** Group consecutive lessons that belong to the same Coursera lesson container. */
export function groupLessons(lessons: Lesson[]): LessonGroup[] {
  const groups: LessonGroup[] = [];
  for (const lesson of lessons) {
    const title = lesson.group_title ?? '';
    const current = groups[groups.length - 1];
    if (current && current.title === title) current.lessons.push(lesson);
    else groups.push({ title, lessons: [lesson] });
  }
  return groups;
}
