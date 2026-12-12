import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { CourseSummary } from '../api';
import { CourseCard, ProgressBar, TypeBadge } from './ui';

const course: CourseSummary = {
  id: 7,
  slug: 'demo',
  title: 'Demo Course',
  description: 'A short description',
  kind: 'course',
  collection_slug: '',
  collection_title: '',
  artwork_url: null,
  source_url: '',
  module_count: 2,
  lesson_count: 6,
  group_count: 0,
  completed_count: 3,
  progress_percent: 50,
  last_lesson_id: null,
  last_accessed: null,
};

describe('ProgressBar', () => {
  it('clamps the fill to the 0-100 range', () => {
    const { container } = render(<ProgressBar value={140} />);
    const fill = container.querySelector<HTMLElement>('[style*="width"]');
    expect(fill?.style.width).toBe('100%');
    const { container: negative } = render(<ProgressBar value={-20} />);
    const empty = negative.querySelector<HTMLElement>('[style*="width"]');
    expect(empty?.style.width).toBe('0%');
  });
});

describe('TypeBadge', () => {
  it('labels lesson types for humans', () => {
    render(<TypeBadge type="reading" />);
    expect(screen.getByText('Reading')).toBeInTheDocument();
  });

  it('marks unavailable content clearly', () => {
    render(<TypeBadge type="unavailable" />);
    expect(screen.getByText('Not downloaded')).toBeInTheDocument();
  });
});

describe('CourseCard', () => {
  it('shows title, counts and progress', () => {
    render(
      <MemoryRouter>
        <CourseCard course={course} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Demo Course')).toBeInTheDocument();
    expect(screen.getByText('2 modules · 6 lessons')).toBeInTheDocument();
    expect(screen.getByText('50%')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Continue learning' })).toHaveAttribute('href', '/courses/7');
  });

  it('falls back to initials when no artwork exists', () => {
    const { container } = render(
      <MemoryRouter>
        <CourseCard course={course} />
      </MemoryRouter>,
    );
    expect(container.textContent).toContain('DC');
    expect(container.querySelector('img')).toBeNull();
  });
});
