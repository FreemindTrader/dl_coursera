import type { Lesson } from '../api';
import { AudioLesson, AttachmentLinks, ReadingLesson, UnavailableMedia, VideoLesson } from './players';
import { TypeBadge } from './ui';

type Props = {
  lesson: Lesson;
  courseId: number;
  onSavePosition: (seconds: number) => void;
  onCompleted: () => void;
  onToggleComplete: (completed: boolean) => void;
  saving: boolean;
};

export function LessonView({ lesson, courseId, onSavePosition, onCompleted, onToggleComplete, saving }: Props) {
  const primary = lesson.resources.find((resource) => resource.kind === 'video')
    ?? lesson.resources.find((resource) => resource.kind === 'reading')
    ?? lesson.resources.find((resource) => resource.kind === 'audio');
  const subtitles = lesson.resources.filter((resource) => resource.kind === 'subtitle');

  return (
    <div className="min-h-[320px]">
      <div className="flex flex-wrap items-center gap-2">
        <TypeBadge type={lesson.lesson_type} />
        {lesson.progress.completed ? (
          <span className="text-xs font-medium text-emerald-600">Completed</span>
        ) : null}
        {subtitles.length ? (
          <span className="text-xs text-slate-500">
            {subtitles.length} subtitle track{subtitles.length === 1 ? '' : 's'}
          </span>
        ) : null}
        <button
          className={`ml-auto ${lesson.progress.completed ? 'btn-secondary' : 'btn-primary'} !px-3 !py-1.5 text-xs`}
          onClick={() => onToggleComplete(!lesson.progress.completed)}
          disabled={saving}
        >
          {saving ? 'Saving…' : lesson.progress.completed ? 'Mark as incomplete' : 'Mark as complete'}
        </button>
      </div>
      <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900">{lesson.title}</h1>

      <div className="mt-6">
        {!lesson.available || !primary ? (
          <UnavailableMedia kind={lesson.lesson_type === 'quiz' ? 'quiz' : lesson.lesson_type} />
        ) : lesson.lesson_type === 'video' ? (
          <VideoLesson lesson={lesson} onSavePosition={onSavePosition} onCompleted={onCompleted} />
        ) : lesson.lesson_type === 'audio' ? (
          <AudioLesson lesson={lesson} onSavePosition={onSavePosition} onCompleted={onCompleted} />
        ) : lesson.lesson_type === 'reading' ? (
          <ReadingLesson lesson={lesson} courseId={courseId} />
        ) : lesson.lesson_type === 'quiz' ? (
          <QuizPanel />
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
            This lesson is an attachment. Use the download links below.
          </div>
        )}
      </div>

      {lesson.lesson_type === 'quiz' && lesson.available ? <QuizPanel /> : null}

      <AttachmentLinks lesson={lesson} />
    </div>
  );
}

function QuizPanel() {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
      <h2 className="text-base font-semibold text-slate-900">Practice quiz</h2>
      <p className="mt-2">
        Coursera does not expose quiz answer keys to downloads. This platform does not invent
        answers, so the quiz runs in self-review mode: read the questions and lecture material and
        mark the lesson complete when you are satisfied.
      </p>
      <p className="mt-2 text-xs text-slate-500">
        If the quiz was downloaded with <code className="rounded bg-slate-100 px-1">--quiz</code>,
        its files appear under downloadable resources. Graded assignments are out of scope.
      </p>
    </div>
  );
}
