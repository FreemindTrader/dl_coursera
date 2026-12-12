import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import {
  cancelDownload,
  createDownload,
  fetchDownloads,
  fetchSettings,
  retryDownload,
  type DownloadJob,
} from '../api';
import { EmptyState, ErrorPanel, ProgressBar, Spinner } from '../components/ui';

const statusTones: Record<string, string> = {
  queued: 'bg-slate-100 text-slate-600',
  running: 'bg-brand-50 text-brand-700',
  importing: 'bg-violet-50 text-violet-700',
  completed: 'bg-emerald-50 text-emerald-700',
  failed: 'bg-rose-50 text-rose-700',
  cancelled: 'bg-amber-50 text-amber-700',
};

function JobRow({ job }: { job: DownloadJob }) {
  const queryClient = useQueryClient();
  const [showLog, setShowLog] = useState(false);
  const detail = useQuery({
    queryKey: ['download-log', job.id],
    queryFn: async () => {
      const response = await fetch(`/api/downloads/${job.id}`);
      if (!response.ok) throw new Error('Could not load log');
      return (await response.json()) as DownloadJob;
    },
    enabled: showLog,
  });

  const cancel = useMutation({
    mutationFn: () => cancelDownload(job.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['downloads'] }),
  });
  const retry = useMutation({
    mutationFn: () => retryDownload(job.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['downloads'] }),
  });

  const active = ['queued', 'running', 'importing'].includes(job.status);
  return (
    <li className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${statusTones[job.status] ?? 'bg-slate-100 text-slate-600'}`}>
          {job.status}
        </span>
        <span className="text-sm font-semibold text-slate-800">{job.slug}</span>
        {job.spec ? <span className="text-[11px] text-slate-400">specialization</span> : null}
        <span className="ml-auto text-xs text-slate-400">{job.progress.toFixed(0)}%</span>
      </div>
      <p className="mt-1 truncate text-xs text-slate-500">{job.url}</p>
      <div className="mt-2 flex items-center gap-2">
        <ProgressBar value={job.progress} />
      </div>
      {job.message ? <p className="mt-1 truncate text-xs text-slate-500">{job.message}</p> : null}
      {job.error ? <p className="mt-1 text-xs text-rose-600">{job.error}</p> : null}
      <div className="mt-2 flex flex-wrap gap-2">
        {active ? (
          <button className="btn-secondary !px-2.5 !py-1 text-xs" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
            Cancel
          </button>
        ) : null}
        {['failed', 'cancelled'].includes(job.status) ? (
          <button className="btn-secondary !px-2.5 !py-1 text-xs" onClick={() => retry.mutate()} disabled={retry.isPending}>
            Retry
          </button>
        ) : null}
        <button className="text-xs text-brand-700 hover:underline" onClick={() => setShowLog((open) => !open)}>
          {showLog ? 'Hide log' : 'Show log'}
        </button>
      </div>
      {showLog ? (
        <pre className="mt-2 max-h-56 overflow-auto rounded bg-slate-900 p-3 text-[11px] leading-relaxed text-slate-100">
          {detail.data?.recent_log?.join('\n') || (detail.isLoading ? 'Loading…' : 'No log output yet.')}
        </pre>
      ) : null}
    </li>
  );
}

export function DownloadsPage() {
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ['settings'], queryFn: fetchSettings });
  const jobs = useQuery({
    queryKey: ['downloads'],
    queryFn: fetchDownloads,
    refetchInterval: (query) => (query.state.data?.some((job) => ['queued', 'running', 'importing'].includes(job.status)) ? 2000 : false),
  });

  const [url, setUrl] = useState('');
  const [destination, setDestination] = useState('');
  const [subtitles, setSubtitles] = useState('');
  const [quizzes, setQuizzes] = useState(false);
  const [readingAudio, setReadingAudio] = useState(false);

  const start = useMutation({
    mutationFn: () =>
      createDownload({
        url,
        destination: destination.trim() || undefined,
        options: { quizzes, reading_audio: readingAudio, subtitles },
      }),
    onSuccess: () => {
      setUrl('');
      void queryClient.invalidateQueries({ queryKey: ['downloads'] });
    },
  });

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight">Downloads</h1>
      <p className="mt-1 text-sm text-slate-600">
        Downloads run through the existing <code className="rounded bg-slate-100 px-1">dl_coursera</code>{' '}
        command line. A completed download is imported into the library automatically.
      </p>

      <form
        className="card mt-6 space-y-4 p-5"
        onSubmit={(event) => {
          event.preventDefault();
          if (url.trim()) start.mutate();
        }}
      >
        <div>
          <label className="block text-sm font-medium text-slate-700" htmlFor="download-url">
            Coursera URL
          </label>
          <input
            id="download-url"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://www.coursera.org/learn/example-course"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
            required
          />
          <p className="mt-1 text-xs text-slate-500">
            Only coursera.org course, specialization and Professional Certificate URLs are accepted.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700" htmlFor="download-destination">
              Destination (optional)
            </label>
            <input
              id="download-destination"
              value={destination}
              onChange={(event) => setDestination(event.target.value)}
              placeholder={settings.data?.download_dir ?? ''}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700" htmlFor="download-subtitles">
              Subtitle languages (optional)
            </label>
            <input
              id="download-subtitles"
              value={subtitles}
              onChange={(event) => setSubtitles(event.target.value)}
              placeholder="en,zh-CN"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
          </div>
        </div>
        <div className="flex flex-wrap gap-4 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={quizzes} onChange={(event) => setQuizzes(event.target.checked)} />
            Include quizzes
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={readingAudio} onChange={(event) => setReadingAudio(event.target.checked)} />
            Download reading narration
          </label>
        </div>
        {settings.data ? (
          <p className={`text-xs ${settings.data.cookies_exists ? 'text-slate-500' : 'text-amber-700'}`}>
            {settings.data.cookies_exists
              ? 'Cookies file found. Its contents are never displayed.'
              : `No cookies file found at ${settings.data.cookies_path}. Set it in Settings first.`}
          </p>
        ) : null}
        <div className="flex items-center gap-3">
          <button className="btn-primary" type="submit" disabled={start.isPending || !url.trim()}>
            {start.isPending ? 'Starting…' : 'Start download'}
          </button>
          <p className="text-xs text-slate-400">Cancelling stops the actual downloader process.</p>
        </div>
        {start.isError ? <ErrorPanel error={start.error} /> : null}
      </form>

      <section className="mt-8">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Queue</h2>
        {jobs.isLoading ? <Spinner label="Loading jobs…" /> : null}
        {jobs.isError ? <div className="mt-3"><ErrorPanel error={jobs.error} retry={() => jobs.refetch()} /></div> : null}
        {jobs.data && jobs.data.length === 0 ? (
          <div className="mt-3">
            <EmptyState title="No downloads yet">Start with a course URL above.</EmptyState>
          </div>
        ) : null}
        {jobs.data && jobs.data.length > 0 ? (
          <ul className="mt-3 divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white">
            {jobs.data.map((job) => (
              <JobRow key={job.id} job={job} />
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  );
}
