import { Link } from 'react-router-dom';
import type { CourseSummary } from '../api';

export function ProgressBar({ value, className = '' }: { value: number; className?: string }) {
  const safe = Math.max(0, Math.min(100, value));
  return (
    <div className={`h-1.5 w-full overflow-hidden rounded-full bg-slate-200 ${className}`}>
      <div
        className="h-full rounded-full bg-emerald-500 transition-[width] duration-500"
        style={{ width: `${safe}%` }}
      />
    </div>
  );
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-12 text-sm text-slate-500" role="status">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" />
      {label}
    </div>
  );
}

export function ErrorPanel({ error, retry }: { error: unknown; retry?: () => void }) {
  const message = error instanceof Error ? error.message : 'Something went wrong.';
  return (
    <div className="card border-rose-200 bg-rose-50 p-5 text-sm text-rose-800">
      <p className="font-semibold">Could not load this content</p>
      <p className="mt-1">{message}</p>
      {retry ? (
        <button className="btn-secondary mt-3" onClick={retry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
      <p className="text-base font-semibold text-slate-800">{title}</p>
      {children ? <div className="mx-auto mt-2 max-w-xl text-sm text-slate-600">{children}</div> : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

const typeLabels: Record<string, string> = {
  video: 'Video',
  audio: 'Audio',
  reading: 'Reading',
  quiz: 'Practice quiz',
  attachment: 'Attachment',
  unavailable: 'Not downloaded',
};

export function TypeBadge({ type }: { type: string }) {
  const tones: Record<string, string> = {
    video: 'bg-brand-50 text-brand-700',
    audio: 'bg-violet-50 text-violet-700',
    reading: 'bg-emerald-50 text-emerald-700',
    quiz: 'bg-amber-50 text-amber-700',
    attachment: 'bg-slate-100 text-slate-600',
    unavailable: 'bg-rose-50 text-rose-700',
  };
  return (
    <span className={`inline-flex rounded px-1.5 py-0.5 text-[11px] font-medium ${tones[type] ?? tones.attachment}`}>
      {typeLabels[type] ?? type}
    </span>
  );
}

export function LessonTypeIcon({ type }: { type: string }) {
  const common = 'h-4 w-4 shrink-0';
  if (type === 'video') {
    return (
      <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
        <path d="M4 4.5A1.5 1.5 0 0 1 5.5 3h6A1.5 1.5 0 0 1 13 4.5v11a1.5 1.5 0 0 1-1.5 1.5h-6A1.5 1.5 0 0 1 4 15.5v-11Z" opacity=".35" />
        <path d="M14 7.2a1 1 0 0 1 1.6-.8l1.4 1.1a1.2 1.2 0 0 1 0 2l-1.4 1.1a1 1 0 0 1-1.6-.8V7.2Z" />
      </svg>
    );
  }
  if (type === 'audio') {
    return (
      <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
        <path d="M9 3.5a1 1 0 0 1 1 1v11a1 1 0 0 1-1.6.8L5 13.5H3.5A1.5 1.5 0 0 1 2 12V8a1.5 1.5 0 0 1 1.5-1.5H5l3.4-2.8a1 1 0 0 1 .6-.2Z" />
        <path d="M13 7a4 4 0 0 1 0 6" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    );
  }
  if (type === 'reading') {
    return (
      <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
        <path d="M3 4.75A1.75 1.75 0 0 1 4.75 3H16v14H4.75A1.75 1.75 0 0 1 3 15.25V4.75Zm2.25-.75a.75.75 0 0 0-.75.75v10.5c0 .414.336.75.75.75H14.5V4H5.25Z" />
        <path d="M6.5 7h5M6.5 9.5h5M6.5 12h3" stroke="#fff" strokeWidth="1" />
      </svg>
    );
  }
  if (type === 'quiz') {
    return (
      <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
        <path d="M10 2.5a1 1 0 0 1 .9.56l1.7 3.5 3.85.5a1 1 0 0 1 .56 1.7l-2.8 2.7.72 3.86a1 1 0 0 1-1.47 1.05L10 14.6l-3.46 1.77a1 1 0 0 1-1.47-1.05l.72-3.86-2.8-2.7a1 1 0 0 1 .56-1.7l3.85-.5 1.7-3.5A1 1 0 0 1 10 2.5Z" />
      </svg>
    );
  }
  if (type === 'unavailable') {
    return (
      <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
        <path d="M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm0 3.2a1 1 0 0 1 1 1v3.3a1 1 0 0 1-2 0V7.2a1 1 0 0 1 1-1Zm0 7.4a1.1 1.1 0 1 1 0-2.2 1.1 1.1 0 0 1 0 2.2Z" />
      </svg>
    );
  }
  return (
    <svg className={common} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
      <path d="M5 2.5h6.5L15 6v11.5H5v-15Z" opacity=".35" />
      <path d="M4 4.5A1.5 1.5 0 0 1 5.5 3h6.3L15 6.2v9.3a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 4 15.5v-11Z" fillOpacity=".18" />
    </svg>
  );
}

export function CourseThumb({ course }: { course: { id: number; title: string; artwork_url: string | null } }) {
  if (course.artwork_url) {
    return (
      <img
        src={course.artwork_url}
        alt=""
        className="h-full w-full object-cover"
        onError={(event) => {
          (event.currentTarget as HTMLImageElement).style.display = 'none';
        }}
      />
    );
  }
  const initials = course.title
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 3)
    .map((word) => word[0]?.toUpperCase())
    .join('');
  return (
    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-800 to-brand-500">
      <span className="text-2xl font-semibold tracking-wide text-white/90">{initials || 'C'}</span>
    </div>
  );
}

export function CourseCard({ course }: { course: CourseSummary }) {
  const target =
    course.last_lesson_id != null
      ? `/courses/${course.id}/learn/${course.last_lesson_id}`
      : `/courses/${course.id}`;
  return (
    <article className="card group flex flex-col overflow-hidden transition-shadow hover:shadow-lg">
      <Link to={`/courses/${course.id}`} className="block aspect-[16/9] overflow-hidden bg-slate-100">
        <CourseThumb course={course} />
      </Link>
      <div className="flex flex-1 flex-col p-4">
        <Link to={`/courses/${course.id}`} className="text-base font-semibold leading-snug text-slate-900 group-hover:text-brand-800">
          {course.title}
        </Link>
        {course.description ? (
          <p className="mt-1 line-clamp-2 text-sm text-slate-600">{course.description}</p>
        ) : null}
        <p className="mt-3 text-xs text-slate-500">
          {course.module_count} modules · {course.group_count || course.lesson_count} lessons
        </p>
        <div className="mt-2 flex items-center gap-2">
          <ProgressBar value={course.progress_percent} />
          <span className="w-9 text-right text-xs font-medium text-slate-500">
            {Math.round(course.progress_percent)}%
          </span>
        </div>
        <Link to={target} className="btn-primary mt-4 w-full">
          {course.completed_count > 0 ? 'Continue learning' : 'Start learning'}
        </Link>
      </div>
    </article>
  );
}
