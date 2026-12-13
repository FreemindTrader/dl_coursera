import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  cancelDownload,
  createDownload,
  fetchAuthStatus,
  fetchCourses,
  fetchDownloads,
  fetchEnrolledCourses,
  fetchPrograms,
  fetchSettings,
  retryDownload,
  type AuthStatus,
  type CourseSummary,
  type DownloadJob,
  type EnrolledCourse,
  type EnrolledProgram,
  type Program,
  type Settings,
} from '../api';
import { DashboardCard } from '../components/DashboardCard';
import { ErrorPanel, ProgressBar, Spinner } from '../components/ui';
import { buildCourseCards } from '../lib/courseStates';

function downloadOptions(settings: Settings | undefined) {
  return {
    quizzes: settings?.download_quizzes === 'true',
    reading_audio: settings?.download_reading_audio === 'true',
    subtitles: settings?.subtitle_languages || 'en',
  };
}

function ProgramCard({ program }: { program: Program }) {
  const to = `/programs/${encodeURIComponent(program.collection_slug)}`;
  const initials = program.title.split(/\s+/).slice(0, 3).map((word) => word[0]?.toUpperCase()).join('') || 'C';
  const src = program.artwork_url ?? `/api/coursera/poster/${encodeURIComponent(program.collection_slug)}?type=program`;
  return (
    <article className="card group flex flex-col overflow-hidden transition-shadow hover:shadow-lg">
      <Link to={to} className="block aspect-[16/9] overflow-hidden bg-slate-100 dark:bg-slate-800">
        <div className="relative h-full w-full bg-gradient-to-br from-brand-800 to-brand-500">
          <span className="absolute inset-0 flex items-center justify-center text-2xl font-semibold tracking-wide text-white/90">
            {initials}
          </span>
          <img
            src={src}
            alt=""
            referrerPolicy="no-referrer"
            className="absolute inset-0 h-full w-full object-cover"
            onError={(event) => {
              (event.currentTarget as HTMLImageElement).style.display = 'none';
            }}
          />
        </div>
      </Link>
      <div className="flex flex-1 flex-col p-4">
        <p className="text-xs font-medium uppercase tracking-wide text-brand-700 dark:text-brand-300">
          Specialization · {program.course_count} courses
        </p>
        <Link to={to} className="text-base font-semibold leading-snug text-slate-900 group-hover:text-brand-700 dark:text-slate-100 dark:group-hover:text-brand-300">
          {program.title}
        </Link>
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Learning Progress: {Math.round(program.progress_percent)}%
        </p>
        <div className="mt-2 flex items-center gap-2">
          <ProgressBar value={program.progress_percent} />
        </div>
        <div className="mt-auto pt-4">
          <Link to={to} className="btn-primary w-full">
            View Courses
          </Link>
        </div>
      </div>
    </article>
  );
}

const ACTIVE_JOB_STATES = new Set(['queued', 'running', 'importing']);

function OnlineProgramCard({
  program,
  job,
  onDownloadAll,
  onRetry,
  pending,
  error,
}: {
  program: EnrolledProgram;
  job?: DownloadJob;
  onDownloadAll: (slug: string) => void;
  onRetry: (jobId: number) => void;
  pending: boolean;
  error?: string | null;
}) {
  const initials = program.title.split(/\s+/).slice(0, 3).map((word) => word[0]?.toUpperCase()).join('') || 'C';
  // Never hotlink Coursera's CDN: the poster endpoint caches the cover on the server.
  const src = `/api/coursera/poster/${encodeURIComponent(program.slug)}?type=program`;
  const allInLibrary = program.course_count > 0 && program.in_library_courses >= program.course_count;
  const active = Boolean(job && ACTIVE_JOB_STATES.has(job.status));
  const failed = job?.status === 'failed';
  return (
    <article className="card group flex flex-col overflow-hidden transition-shadow hover:shadow-lg">
      <div className="block aspect-[16/9] overflow-hidden bg-slate-100 dark:bg-slate-800">
        <div className="relative h-full w-full bg-gradient-to-br from-brand-800 to-brand-500">
          <span className="absolute inset-0 flex items-center justify-center text-2xl font-semibold tracking-wide text-white/90">
            {initials}
          </span>
          <img
            src={src}
            alt=""
            referrerPolicy="no-referrer"
            className="absolute inset-0 h-full w-full object-cover"
            onError={(event) => {
              (event.currentTarget as HTMLImageElement).style.display = 'none';
            }}
          />
        </div>
      </div>
      <div className="flex flex-1 flex-col p-4">
        {program.partner_name ? (
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
            {program.partner_name}
          </p>
        ) : null}
        <p className="text-base font-semibold leading-snug text-slate-900 dark:text-slate-100">{program.title}</p>
        {program.description ? (
          <p className="mt-1 line-clamp-2 text-sm text-slate-600 dark:text-slate-400">{program.description}</p>
        ) : null}
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Specialization · {program.course_count} courses
          {program.in_library_courses > 0
            ? ` · ${program.in_library_courses} of ${program.course_count} in your library`
            : ''}
        </p>
        {active ? (
          <>
            <div className="mt-2 flex items-center gap-2">
              <ProgressBar value={job?.progress ?? 0} />
              <span className="w-9 text-right text-xs font-medium text-slate-500 dark:text-slate-400">
                {Math.round(job?.progress ?? 0)}%
              </span>
            </div>
            {job?.status === 'importing' ? (
              <p className="mt-1 text-xs text-amber-700 dark:text-amber-300">Preparing course…</p>
            ) : null}
          </>
        ) : null}
        {error ? (
          <p className="mt-2 text-xs text-rose-700 dark:text-rose-400">{error}</p>
        ) : null}
        <div className="mt-auto space-y-2 pt-4">
          {active ? (
            <Link to="/downloads" className="btn-secondary w-full">View download status</Link>
          ) : failed && job ? (
            <>
              {job.error ? (
                <p className="line-clamp-1 text-xs text-rose-700 dark:text-rose-400" title={job.error}>
                  {job.error}
                </p>
              ) : null}
              <button className="btn-primary w-full" onClick={() => onRetry(job.id)}>Retry download</button>
            </>
          ) : allInLibrary ? (
            <span className="inline-flex w-full items-center justify-center rounded-lg bg-emerald-100 px-3 py-2 text-sm font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              All courses in your library
            </span>
          ) : (
            <button className="btn-primary w-full" disabled={pending} onClick={() => onDownloadAll(program.slug)}>
              {pending ? 'Starting…' : program.in_library_courses > 0 ? 'Download remaining courses' : 'Download all courses'}
            </button>
          )}
        </div>
      </div>
    </article>
  );
}

function AuthBanner({ auth }: { auth: AuthStatus | undefined }) {
  const navigate = useNavigate();
  if (!auth || auth.authenticated || auth.login_in_progress) return null;
  return (
    <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
      <p className="font-semibold">
        {auth.cookies_exists ? 'Your Coursera session has expired' : 'Coursera is not connected'}
      </p>
      <p className="mt-1">
        {auth.error ?? 'Log in to see your enrolled courses and download new ones.'} Downloaded
        courses below remain fully available offline.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="btn-primary" onClick={() => navigate('/login')}>
          {auth.cookies_exists ? 'Reconnect to Coursera' : 'Login to Coursera'}
        </button>
        <Link to="/slug-dl" className="btn-secondary">Download by slug instead</Link>
      </div>
    </div>
  );
}

export function MyCoursesPage() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState('');

  const auth = useQuery<AuthStatus>({
    queryKey: ['auth'],
    queryFn: () => fetchAuthStatus(true),
    refetchInterval: 15_000,
  });
  const enrolled = useQuery({
    queryKey: ['coursera', 'enrolled'],
    // Revalidate against Coursera on every visit so new subscriptions made on
    // coursera.org show up immediately (cached data is shown while it runs).
    queryFn: () => fetchEnrolledCourses('', true),
    refetchOnMount: 'always',
  });
  const courses = useQuery({ queryKey: ['courses'], queryFn: () => fetchCourses() });
  const programs = useQuery({ queryKey: ['programs'], queryFn: fetchPrograms });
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
    void queryClient.invalidateQueries({ queryKey: ['programs'] });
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
  const downloadAll = useMutation({
    mutationFn: (slug: string) =>
      createDownload({
        url: `https://www.coursera.org/specializations/${slug}`,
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

  const programCards = useMemo(() => {
    const list = programs.data?.programs ?? [];
    const needle = query.trim().toLowerCase();
    return needle
      ? list.filter((program) => program.title.toLowerCase().includes(needle))
      : list;
  }, [programs.data, query]);

  const programSlugs = useMemo(
    () => new Set((programs.data?.programs ?? []).flatMap((program) => program.courses.map((course) => course.slug))),
    [programs.data],
  );
  const standalone = useMemo(
    () => localOnly.filter((card) => !programSlugs.has(card.slug)),
    [localOnly, programSlugs],
  );

  // Enrolled specializations/certificates from Coursera that are not in the local
  // library yet. Coursera only reports one course membership for progressive ("subscribe
  // to the certificate") enrollments, so the backend expands each enrolled course into
  // its containing programs. To avoid flooding the dashboard with programs that merely
  // contain a well-known course, only programs whose entry (first) course is one the
  // user is enrolled in are shown, without duplicates of local programs or titles.
  const localProgramSlugs = useMemo(
    () => new Set((programs.data?.programs ?? []).map((program) => program.collection_slug)),
    [programs.data],
  );
  const localProgramTitles = useMemo(
    () => new Set((programs.data?.programs ?? []).map((program) => program.title.trim().toLowerCase())),
    [programs.data],
  );
  const enrolledSlugs = useMemo(
    () => new Set((enrolled.data?.courses ?? []).map((course) => course.slug)),
    [enrolled.data],
  );
  const onlinePrograms = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const candidates = (enrolled.data?.programs ?? [])
      .filter((program) => !localProgramSlugs.has(program.slug))
      .filter((program) => program.in_library_courses < program.course_count)
      .filter((program) => program.courses.length > 0 && enrolledSlugs.has(program.courses[0].slug))
      .sort((a, b) => b.in_library_courses - a.in_library_courses || b.course_count - a.course_count);
    const seenTitles = new Set(localProgramTitles);
    const unique = candidates.filter((program) => {
      const title = program.title.trim().toLowerCase();
      if (seenTitles.has(title)) return false;
      seenTitles.add(title);
      return true;
    });
    return needle
      ? unique.filter((program) =>
          `${program.title} ${program.slug} ${program.partner_name ?? ''}`.toLowerCase().includes(needle),
        )
      : unique;
  }, [enrolled.data, localProgramSlugs, localProgramTitles, enrolledSlugs, query]);

  // Latest download job per slug so program cards can show live download state.
  const latestJobBySlug = useMemo(() => {
    const map = new Map<string, DownloadJob>();
    for (const job of jobs.data ?? []) {
      const existing = map.get(job.slug);
      if (!existing || job.id > existing.id) map.set(job.slug, job);
    }
    return map;
  }, [jobs.data]);

  if (enrolled.isLoading || courses.isLoading || programs.isLoading) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><Spinner label="Loading your courses…" /></div>;
  }
  if (enrolled.isError) {
    return <div className="mx-auto max-w-7xl px-4 py-8"><ErrorPanel error={enrolled.error} retry={() => enrolled.refetch()} /></div>;
  }

  const hasContent = filtered.length > 0 || programCards.length > 0 || onlinePrograms.length > 0 || standalone.length > 0;

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">My Courses</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Your learning programs, enrolled courses and downloads — download and continue learning offline.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search courses and programs"
            aria-label="Search courses and programs"
            className="w-56 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
          <button
            className="btn-secondary"
            onClick={() => {
              void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
              void queryClient.invalidateQueries({ queryKey: ['courses'] });
              void queryClient.invalidateQueries({ queryKey: ['programs'] });
              void queryClient.invalidateQueries({ queryKey: ['auth'] });
            }}
          >
            Refresh
          </button>
        </div>
      </div>

      <AuthBanner auth={auth.data} />

      {hasContent ? (
        <>
          {programCards.length > 0 || onlinePrograms.length > 0 ? (
            <section className="mt-8">
              <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Specializations & Certificates</h2>
              <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {programCards.map((program) => (
                  <ProgramCard key={program.collection_slug} program={program} />
                ))}
                {onlinePrograms.map((program) => (
                  <OnlineProgramCard
                    key={program.slug}
                    program={program}
                    job={latestJobBySlug.get(program.slug)}
                    onDownloadAll={(slug) => downloadAll.mutate(slug)}
                    onRetry={(jobId) => retry.mutate(jobId)}
                    pending={downloadAll.isPending}
                    error={downloadAll.isError ? String(downloadAll.error) : null}
                  />
                ))}
              </div>
            </section>
          ) : null}

          {filtered.length > 0 ? (
            <section className={programCards.length > 0 || onlinePrograms.length > 0 ? 'mt-10' : 'mt-8'}>
              {programCards.length > 0 || onlinePrograms.length > 0 ? (
                <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Enrolled courses</h2>
              ) : null}
              <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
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
            </section>
          ) : null}

          {standalone.length > 0 ? (
            <section className="mt-10">
              <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Downloaded courses</h2>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
                Courses in your local library. They stay fully accessible without a Coursera connection.
              </p>
              <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {standalone.map((card) => (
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
          <p className="text-base font-semibold text-slate-800 dark:text-slate-200">Nothing here yet</p>
          <p className="mx-auto mt-2 max-w-xl text-sm text-slate-600 dark:text-slate-400">
            Log in to Coursera to see your enrolled courses, or download a course by its slug.
          </p>
          <Link to="/login" className="btn-primary mt-5 inline-flex">Login to Coursera</Link>
        </div>
      )}
    </div>
  );
}
