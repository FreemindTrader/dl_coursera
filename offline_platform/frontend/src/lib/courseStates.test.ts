import { describe, expect, it } from 'vitest';
import type { CourseSummary, DownloadJob, EnrolledCourse } from '../api';
import { buildCourseCards } from './courseStates';

function enrolled(slug: string): EnrolledCourse {
  return {
    id: `id-${slug}`,
    slug,
    title: `Course ${slug}`,
    description: 'A course description.',
    photo_url: null,
    partner_name: 'Partner',
    in_library: false,
  };
}

function local(slug: string, id: number, completedCount: number, total: number): CourseSummary {
  return {
    id,
    slug,
    title: `Course ${slug}`,
    description: 'A course description.',
    kind: 'course',
    collection_slug: '',
    collection_title: '',
    artwork_url: null,
    source_url: '',
    module_count: 1,
    lesson_count: total,
    group_count: 0,
    completed_count: completedCount,
    progress_percent: total === 0 ? 0 : (completedCount / total) * 100,
    last_lesson_id: completedCount > 0 ? 7 : null,
    last_accessed: null,
  };
}

function job(slug: string, status: string, progress: number): DownloadJob {
  return {
    id: 1,
    slug,
    url: `https://www.coursera.org/learn/${slug}`,
    spec: false,
    destination: 'C:/Coursera/Archive',
    status,
    progress,
    message: 'Downloading: example',
    error: '',
    created_at: '2026-12-13T00:00:00Z',
    started_at: null,
    finished_at: null,
  };
}

describe('buildCourseCards', () => {
  it('state A: not downloaded shows available with no learning progress', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [], []);
    expect(cards[0].state).toBe('available');
    expect(cards[0].learning_progress).toBe(0);
    expect(cards[0].download_progress).toBe(0);
    expect(cards[0].local_course_id).toBeNull();
  });

  it('state B: active job reports real download progress', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [], [job('alpha', 'running', 67)]);
    expect(cards[0].state).toBe('downloading');
    expect(cards[0].download_progress).toBe(67);
  });

  it('state C: downloaded, never studied, shows Start Learning at 0%', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [local('alpha', 11, 0, 10)], []);
    expect(cards[0].state).toBe('not-started');
    expect(cards[0].learning_progress).toBe(0);
    expect(cards[0].local_course_id).toBe(11);
  });

  it('state D: partial completion shows in progress', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [local('alpha', 11, 4, 10)], []);
    expect(cards[0].state).toBe('in-progress');
    expect(cards[0].learning_progress).toBe(40);
    expect(cards[0].last_lesson_id).toBe(7);
  });

  it('state E: full completion shows completed', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [local('alpha', 11, 10, 10)], []);
    expect(cards[0].state).toBe('completed');
    expect(cards[0].learning_progress).toBe(100);
  });

  it('preparing: transfer finished but course is not indexed yet', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [], [job('alpha', 'completed', 100)]);
    expect(cards[0].state).toBe('preparing');
  });

  it('preparing while import is running', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [], [job('alpha', 'importing', 95)]);
    expect(cards[0].state).toBe('preparing');
  });

  it('failed download exposes the job for retry', () => {
    const { cards } = buildCourseCards([enrolled('alpha')], [], [job('alpha', 'failed', 30)]);
    expect(cards[0].state).toBe('failed');
    expect(cards[0].job_id).toBe(1);
  });

  it('local-only library courses stay accessible when not enrolled', () => {
    const { cards, localOnly } = buildCourseCards([enrolled('alpha')], [local('beta', 22, 2, 4)], []);
    expect(cards).toHaveLength(1);
    expect(localOnly[0].slug).toBe('beta');
    expect(localOnly[0].state).toBe('in-progress');
    expect(localOnly[0].enrolled).toBe(false);
  });

  it('local course keeps progress when enrollment is temporarily unavailable', () => {
    const { cards, localOnly } = buildCourseCards([], [local('beta', 22, 1, 2)], []);
    expect(cards).toHaveLength(0);
    expect(localOnly[0].learning_progress).toBe(50);
  });
});
