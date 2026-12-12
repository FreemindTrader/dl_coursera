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
  const quizPage = lesson.lesson_type === 'quiz'
    && lesson.resources.some((resource) => resource.kind === 'reading');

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
        {lesson.available ? (
          <button
            className={`ml-auto ${lesson.progress.completed ? 'btn-secondary' : 'btn-primary'} !px-3 !py-1.5 text-xs`}
            onClick={() => onToggleComplete(!lesson.progress.completed)}
            disabled={saving}
          >
            {saving ? 'Saving…' : lesson.progress.completed ? 'Mark as incomplete' : 'Mark as complete'}
          </button>
        ) : (
          <span className="ml-auto text-xs font-medium text-amber-700">
            Coursera withheld this item from this account
          </span>
        )}
      </div>
      {lesson.group_title ? (
        <p className="mt-3 text-xs font-medium uppercase tracking-wide text-slate-400">{lesson.group_title}</p>
      ) : null}
      <h1 className={`${lesson.group_title ? 'mt-1' : 'mt-3'} text-2xl font-semibold tracking-tight text-slate-900`}>{lesson.title}</h1>

      <div className="mt-6">
        {lesson.lesson_type === 'quiz' ? (
          quizPage ? (
            <div>
              <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                Offline practice quiz. Coursera does not expose answer keys, so nothing is graded
                here; read the questions below and mark the item complete when you are satisfied.
              </div>
              <ReadingLesson lesson={lesson} courseId={courseId} />
            </div>
          ) : lesson.available ? (
            <QuizPanel />
          ) : (
            <UnavailableMedia kind="quiz" />
          )
        ) : !lesson.available || !primary ? (
          <UnavailableMedia kind={lesson.lesson_type} />
        ) : lesson.lesson_type === 'video' ? (
          <VideoLesson lesson={lesson} onSavePosition={onSavePosition} onCompleted={onCompleted} />
        ) : lesson.lesson_type === 'audio' ? (
          <AudioLesson lesson={lesson} onSavePosition={onSavePosition} onCompleted={onCompleted} />
        ) : lesson.lesson_type === 'reading' ? (
          <ReadingLesson lesson={lesson} courseId={courseId} />
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
            This lesson is an attachment. Use the download links below.
          </div>
        )}
      </div>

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
        When the quiz page was downloaded with <code className="rounded bg-slate-100 px-1">--quiz</code>,
        its questions are shown above. Graded assignments are out of scope.
      </p>
    </div>
  );
}
