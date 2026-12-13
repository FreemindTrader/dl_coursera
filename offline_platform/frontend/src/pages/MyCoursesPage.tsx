import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  cancelDownload,
  createDownload,
  fetchCourseraSession,
  fetchCourses,
  fetchDownloads,
  fetchEnrolledCourses,
  fetchSettings,
  retryDownload,
  type CourseSummary,
  type DownloadJob,
  type EnrolledCourse,
  type Settings,
} from '../api';
import { ErrorPanel, Spinner } from '../components/ui';
import { buildCourseCards, stateLabels, type CourseCard, type CourseCardState } from '../lib/courseStates';

function downloadOptions(settings: Settings | undefined) {
  return {
    quizzes: settings?.download_quizzes === 'true',
    reading_audio: settings?.download_reading_audio === 'true',
    subtitles: settings?.subtitle_languages || 'en',
  };
}

const badgeTones: Record<CourseCardState, string> = {
  available: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  downloading: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300',
  preparing: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
  failed: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  'not-started': 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  'in-progress': 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  completed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
};

function DownloadBar({ card }: { card: CourseCard }) {
  return (
    <div className="mt-2 flex items-center gap-2">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div
          className="h-full rounded-full bg-blue-500 transition-[width] duration-500"
          style={{ width: `${Math.max(0, Math.min(100, card.download_progress))}%` }}
        />
      </div>
      <span className="w-9 text-right text-xs font-medium text-slate-500 dark:text-slate-400">
        {Math.round(card.download_progress)}%
      </span>
    </div>
  );
}

function LearningBar({ card }: { card: CourseCard }) {
  return (
    <div className="mt-2 flex items-center gap-2">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div
          className="h-full rounded-full bg-emerald-500 transition-[width] duration-500"
          style={{ width: `${Math.max(0, Math.min(100, card.learning_progress))}%` }}
        />
      </div>
      <span className="w-9 text-right text-xs font-medium text-slate-500 dark:text-slate-400">
        {Math.round(card.learning_progress)}%
      </span>
    </div>
  );
}

function Thumb({ card }: { card: CourseCard }) {
  const to = card.local_course_id ? `/courses/${card.local_course_id}` : undefined;
  const body = card.photo_url ? (
    <img
      src={card.photo_url}
      alt=""
      className="h-full w-full object-cover"
      referrerPolicy="no-referrer"
      onError={(event) => {
        (event.currentTarget as HTMLImageElement).style.display = 'none';
      }}
    />
  ) : (
    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-800 to-brand-500">
      <span className="text-2xl font-semibold tracking-wide text-white/90">
        {card.title.split(/\s+/).slice(0, 3).map((word) => word[0]?.toUpperCase()).join('') || 'C'}
      </span>
    </div>
  );
  return (
    <div className="block aspect-[16/9] overflow-hidden bg-slate-100 dark:bg-slate-800">
      {to ? <Link to={to}>{body}</Link> : body}
    </div>
  );
}

function DashboardCard({
  card,
  onDownload,
  onCancel,
  onRetry,
}: {
  card: CourseCard;
  onDownload: (slug: string) => void;
  onCancel: (jobId: number) => void;
  onRetry: (jobId: number) => void;
}) {
  const navigate = useNavigate();
  const learnHref = `/courses/${card.local_course_id}/learn`;
  const action = (() => {
    switch (card.state) {
      case 'available':
        return (
          <button className="btn-primary mt-4 w-full" onClick={() => onDownload(card.slug)}>
            Download
          </button>
        );
      case 'downloading':
        return (
          <button
            className="btn-secondary mt-4 w-full"
            onClick={() => card.job_id && onCancel(card.job_id)}
          >
            Cancel download
          </button>
        );
      case 'preparing':
        return null;
      case 'failed':
        return (
          <button
            className="btn-primary mt-4 w-full"
            onClick={() => card.job_id && onRetry(card.job_id)}
          >
            Retry download
          </button>
        );
      case 'not-started':
        return (
          <button
            className="btn-primary mt-4 w-full"
            onClick={() => navigate(learnHref)}
            disabled={!card.local_course_id}
          >
            Start Learning
          </button>
        );
      case 'in-progress':
        return (
          <button
            className="btn-primary mt-4 w-full"
            onClick={() => navigate(learnHref)}
            disabled={!card.local_course_id}
          >
            Continue Learning
          </button>
        );
      case 'completed':
        return (
          <button
            className="btn-primary mt-4 w-full"
            onClick={() => card.local_course_id && navigate(`/courses/${card.local_course_id}`)}
            disabled={!card.local_course_id}
          >
            Review Course
          </button>
        );
    }
  })();

  return (
    <article className="card group flex flex-col overflow-hidden transition-shadow hover:shadow-lg">
      <Thumb card={card} />
      <div className="flex flex-1 flex-col p-4">
        {card.partner_name ? (
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
            {card.partner_name}
          </p>
        ) : null}
        {card.local_course_id ? (
          <Link
            to={`/courses/${card.local_course_id}`}
            className="text-base font-semibold leading-snug text-slate-900 group-hover:text-brand-700 dark:text-slate-100 dark:group-hover:text-brand-300"
          >
            {card.title}
          </Link>
        ) : (
          <p className="text-base font-semibold leading-snug text-slate-900 dark:text-slate-100">{card.title}</p>
        )}
        {card.description ? (
          <p className="mt-1 line-clamp-2 text-sm text-slate-600 dark:text-slate-400">{card.description}</p>
        ) : null}
        <span className={`mt-3 inline-flex w-fit rounded px-2 py-0.5 text-[11px] font-semibold ${badgeTones[card.state]}`}>
          {stateLabels[card.state]}
        </span>

        {(card.state === 'downloading' || card.state === 'preparing') ? (
          <>
            <DownloadBar card={card} />
            {card.job_message ? (
              <p className="mt-1 line-clamp-1 text-xs text-slate-500 dark:text-slate-400" title={card.job_message}>
                {card.job_message}
              </p>
            ) : null}
          </>
        ) : null}

        {['not-started', 'in-progress', 'completed'].includes(card.state) ? (
          <>
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Learning Progress: {Math.round(card.learning_progress)}%
            </p>
            <LearningBar card={card} />
          </>
        ) : null}

        {card.state === 'failed' && card.job_message ? (
          <p className="mt-3 text-xs text-rose-700 dark:text-rose-400">{card.job_message}</p>
        ) : null}

        {card.state === 'preparing' ? (
          <Link to="/downloads" className="btn-secondary mt-4 w-full">
            View import status
          </Link>
        ) : null}

        {action}
      </div>
    </article>
  );
}

export function MyCoursesPage() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState('');

  const session = useQuery({ queryKey: ['coursera', 'session'], queryFn: fetchCourseraSession });
  const enrolled = useQuery({ queryKey: ['coursera', 'enrolled'], queryFn: () => fetchEnrolledCourses() });
  const courses = useQuery({ queryKey: ['courses'], queryFn: () => fetchCourses() });
  const settings = useQuery({ queryKey: ['settings'], queryFn: fetchSettings });
  const jobs = useQuery<DownloadJob[]>({
    queryKey: ['downloads'],
    queryFn: fetchDownloads,
    refetchInterval: 4000,
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
    void queryClient.invalidateQueries({ queryKey: ['downloads'] });
    void queryClient.invalidateQueries({ queryKey: ['courses'] });
    void queryClient.invalidateQueries({ queryKey: ['health'] });
  };

  const download = useMutation({
    mutationFn: (slug: string) =>
      createDownload({
        url: `https://www.coursera.org/learn/${slug}`,
        options: downloadOptions(settings.data),
      }),
    onSuccess: invalidate,
  });
  const cancel = useMutation({
    mutationFn: (jobId: number) => cancelDownload(jobId),
    onSuccess: invalidate,
  });
  const retry = useMutation({
    mutationFn: (jobId: number) => retryDownload(jobId),
    onSuccess: invalidate,
  });

  const { cards, localOnly } = useMemo(
    () =>
      buildCourseCards(
        (enrolled.data?.courses ?? []) as EnrolledCourse[],
        (courses.data?.courses ?? []) as CourseSummary[],
        jobs.data ?? [],
      ),
    [enrolled.data, courses.data, jobs.data],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return cards;
    return cards.filter((card) =>
      `${card.title} ${card.slug} ${card.partner_name ?? ''}`.toLowerCase().includes(needle),
    );
  }, [cards, query]);

  if (enrolled.isLoading || courses.isLoading) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><Spinner label="Loading your courses…" /></div>;
  }
  if (enrolled.isError) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><ErrorPanel error={enrolled.error} retry={() => enrolled.refetch()} /></div>;
  }

  const authenticated = Boolean(enrolled.data?.authenticated);

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">My Courses</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Download Coursera courses and continue learning them offline.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search enrolled courses"
            aria-label="Search enrolled courses"
            className="w-56 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
          <button
            className="btn-secondary"
            onClick={() => {
              void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
              void queryClient.invalidateQueries({ queryKey: ['courses'] });
            }}
          >
            Refresh
          </button>
        </div>
      </div>

      {!authenticated ? (
        <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
          <p className="font-semibold">Coursera account not connected</p>
          <p className="mt-1">
            {enrolled.data?.error ?? 'Import your Coursera cookies to see your enrolled courses.'} You can still
            learn courses already in your library and download by slug on the Course Slug DL page.
          </p>
          <Link to="/settings" className="btn-secondary mt-3 inline-flex">Open Settings to import cookies</Link>
        </div>
      ) : null}

      {filtered.length > 0 || localOnly.length > 0 ? (
        <>
          <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filtered.map((card) => (
              <DashboardCard
                key={card.slug}
                card={card}
                onDownload={(slug) => download.mutate(slug)}
                onCancel={(jobId) => cancel.mutate(jobId)}
                onRetry={(jobId) => retry.mutate(jobId)}
              />
            ))}
          </div>

          {localOnly.length > 0 ? (
            <section className="mt-10">
              <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">In your library, not in current enrollment</h2>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
                Downloaded courses that are no longer listed in your Coursera enrollment. They stay fully accessible.
              </p>
              <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {localOnly.map((card) => (
                  <DashboardCard
                    key={card.slug}
                    card={card}
                    onDownload={(slug) => download.mutate(slug)}
                    onCancel={(jobId) => cancel.mutate(jobId)}
                    onRetry={(jobId) => retry.mutate(jobId)}
                  />
                ))}
              </div>
            </section>
          ) : null}
        </>
      ) : (
        <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center dark:border-slate-700 dark:bg-slate-900">
          <p className="text-base font-semibold text-slate-800 dark:text-slate-200">No enrolled courses found</p>
          <p className="mx-auto mt-2 max-w-xl text-sm text-slate-600 dark:text-slate-400">
            Connect your Coursera account in Settings, or download a course by its slug.
          </p>
        </div>
      )}

      {session.data && !session.data.authenticated && session.data.error ? (
        <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">{session.data.error}</p>
      ) : null}
    </div>
  );
}
