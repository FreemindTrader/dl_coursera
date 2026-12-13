import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import {
  cancelDownload,
  createDownload,
  fetchCourses,
  fetchDownloads,
  fetchPrograms,
  fetchSettings,
  retryDownload,
  type DownloadJob,
} from '../api';
import { DashboardCard } from '../components/DashboardCard';
import { ErrorPanel, ProgressBar, Spinner } from '../components/ui';
import { buildCourseCards } from '../lib/courseStates';
import type { EnrolledCourse } from '../api';

export function ProgramPage() {
  const { collectionSlug = '' } = useParams();
  const queryClient = useQueryClient();

  const programs = useQuery({ queryKey: ['programs'], queryFn: fetchPrograms });
  const courses = useQuery({ queryKey: ['courses'], queryFn: () => fetchCourses() });
  const settings = useQuery({ queryKey: ['settings'], queryFn: fetchSettings });
  const jobs = useQuery<DownloadJob[]>({
    queryKey: ['downloads'],
    queryFn: fetchDownloads,
    refetchInterval: 4000,
  });

  const program = (programs.data?.programs ?? []).find(
    (entry) => entry.collection_slug === decodeURIComponent(collectionSlug),
  );

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['downloads'] });
    void queryClient.invalidateQueries({ queryKey: ['courses'] });
    void queryClient.invalidateQueries({ queryKey: ['programs'] });
    void queryClient.invalidateQueries({ queryKey: ['health'] });
  };

  const download = useMutation({
    mutationFn: (slug: string) =>
      createDownload({
        url: `https://www.coursera.org/learn/${slug}`,
        options: {
          quizzes: settings.data?.download_quizzes === 'true',
          reading_audio: settings.data?.download_reading_audio === 'true',
          subtitles: settings.data?.subtitle_languages || 'en',
        },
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

  if (programs.isLoading || courses.isLoading) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><Spinner label="Loading program…" /></div>;
  }
  if (programs.isError) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><ErrorPanel error={programs.error} retry={() => programs.refetch()} /></div>;
  }
  if (!program) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <ErrorPanel
          error={new Error('Program not found. It may have been renamed after a library rescan.')}
          retry={() => programs.refetch()}
        />
      </div>
    );
  }

  // Enrollment is intentionally empty here: every member course of the program is shown
  // with its local library state (downloaded progress, learning progress, resume target).
  const { localOnly: cards } = buildCourseCards(
    [] as EnrolledCourse[],
    (courses.data?.courses ?? []).filter(
      (course) => course.collection_slug === program.collection_slug,
    ),
    jobs.data ?? [],
  );

  const missing = cards.filter((card) => card.state === 'available');

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
      <nav className="text-sm text-slate-500 dark:text-slate-400" aria-label="Breadcrumb">
        <Link to="/my-courses" className="hover:underline">My Courses</Link>
        <span className="mx-2" aria-hidden>/</span>
        <span className="text-slate-700 dark:text-slate-300">{program.title}</span>
      </nav>

      <div className="mt-4 flex flex-col gap-5 sm:flex-row sm:items-start">
        <div className="aspect-[16/9] w-full max-w-xs shrink-0 overflow-hidden rounded-xl bg-slate-100 dark:bg-slate-800">
          <div className="relative h-full w-full bg-gradient-to-br from-brand-800 to-brand-500">
            <span className="absolute inset-0 flex items-center justify-center text-2xl font-semibold tracking-wide text-white/90">
              {program.title.split(/\s+/).slice(0, 3).map((word) => word[0]?.toUpperCase()).join('') || 'C'}
            </span>
            <img
              src={program.artwork_url ?? `/api/coursera/poster/${encodeURIComponent(program.collection_slug)}?type=program`}
              alt=""
              referrerPolicy="no-referrer"
              className="absolute inset-0 h-full w-full object-cover"
              onError={(event) => {
                (event.currentTarget as HTMLImageElement).style.display = 'none';
              }}
            />
          </div>
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium uppercase tracking-wide text-brand-700 dark:text-brand-300">
            Specialization · {program.course_count} courses
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            {program.title}
          </h1>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
            {program.completed_count} of {program.lesson_count} lessons completed across the program.
          </p>
          <div className="mt-3 max-w-sm">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Overall learning progress: {Math.round(program.progress_percent)}%
            </p>
            <div className="mt-2">
              <ProgressBar value={program.progress_percent} />
            </div>
          </div>
          <button
            className="btn-primary mt-4"
            onClick={() => missing.forEach((card) => download.mutate(card.slug))}
            disabled={missing.length === 0 || download.isPending}
          >
            {missing.length > 0 ? `Download All (${missing.length} remaining)` : 'All courses downloaded'}
          </button>
        </div>
      </div>

      <section className="mt-8">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Courses in this program</h2>
        <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {cards.map((card) => (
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
    </div>
  );
}
