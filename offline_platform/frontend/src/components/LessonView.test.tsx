import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Lesson } from '../api';
import { LessonView } from './LessonView';

const quiz: Lesson = {
  id: 12,
  module_id: 3,
  title: 'Data Collection Quiz',
  group_title: 'End of Module Review',
  lesson_type: 'quiz',
  position: 5,
  duration: null,
  available: true,
  has_subtitles: false,
  progress: { completed: false, position_seconds: 0, updated_at: null },
  resources: [
    {
      id: 40,
      kind: 'reading',
      name: 'data-collection-quiz.html',
      language: '',
      mime: 'text/html',
      available: true,
    },
  ],
};

const noop = () => {};

const withheld: Lesson = {
  ...quiz,
  id: 13,
  title: 'Check for Understanding',
  group_title: 'Evaluation metrics',
  lesson_type: 'unavailable',
  available: false,
  resources: [],
};

describe('LessonView quiz', () => {
  it('renders one downloaded quiz page instead of duplicating the self-review panel', () => {
    render(
      <LessonView
        lesson={quiz}
        courseId={1}
        onSavePosition={noop}
        onCompleted={noop}
        onToggleComplete={noop}
        saving={false}
      />,
    );

    expect(screen.getByText('End of Module Review')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Data Collection Quiz' })).toBeInTheDocument();
    expect(screen.getByTitle('Data Collection Quiz')).toBeInTheDocument();
    expect(screen.getByText(/Offline practice quiz/)).toBeInTheDocument();
    expect(screen.queryAllByRole('heading', { name: 'Practice quiz' })).toHaveLength(0);
  });

  it('explains a withheld item without offering completion', () => {
    render(
      <LessonView
        lesson={withheld}
        courseId={1}
        onSavePosition={noop}
        onCompleted={noop}
        onToggleComplete={noop}
        saving={false}
      />,
    );

    expect(screen.getByText('No offline copy is available for this item.')).toBeInTheDocument();
    expect(screen.getByText('Coursera withheld this item from this account')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Mark as complete/ })).toBeNull();
  });
});
