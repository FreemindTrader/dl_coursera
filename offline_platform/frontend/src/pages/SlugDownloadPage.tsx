import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import {
  createDownload,
  fetchSettings,
  inspectSlug,
  type Inspection,
  type Settings,
} from '../api';
import { ErrorPanel, Spinner } from '../components/ui';

function normalizeInput(value: string): string {
  const trimmed = value.trim();
  const match = trimmed.match(/coursera\.org\/(?:learn|specializations|professional-certificates)\/([a-z0-9-]+)/i);
  if (match) return match[1].toLowerCase();
  return trimmed.replace(/^https?:\/\//i, '').replace(/[^a-z0-9-]/gi, '-').toLowerCase();
}

export function SlugDownloadPage() {
  const queryClient = useQueryClient();
  const [slug, setSlug] = useState('');
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const settings = useQuery({ queryKey: ['settings'], queryFn: fetchSettings });

  const inspect = useMutation({
    mutationFn: (value: string) => inspectSlug(normalizeInput(value)),
    onSuccess: (data: Inspection) => {
      setSelected(new Set(data.courses.filter((course) => course.slug).map((course) => course.slug)));
    },
  });

  const download = useMutation({
    mutationFn: (targets: { url: string }[]) => Promise.allSettled(targets.map((target) =>
      createDownload({
        url: target.url,
        options: {
          quizzes: settings.data?.download_quizzes === 'true',
          reading_audio: settings.data?.download_reading_audio === 'true',
          subtitles: settings.data?.subtitle_languages || 'en',
        },
      }),
    )),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['downloads'] });
    },
  });

  const downloadSelection = (data: Inspection) => {
    if (data.type === 'course') {
      download.mutate([{ url: `https://www.coursera.org/learn/${data.slug}` }]);
      return;
    }
    const chosen = data.courses.filter((course) => course.slug && selected.has(course.slug));
    if (chosen.length > 0) {
      download.mutate(chosen.map((course) => ({ url: `https://www.coursera.org/learn/${course.slug}` })));
    } else {
      download.mutate([{ url: `https://www.coursera.org/specializations/${data.slug}` }]);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">Course Slug DL</h1>
      <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
        Download a course or specialization by slug or URL, even if it is not in your enrollment list.
      </p>

      <form
        className="card mt-6 flex gap-2 p-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (slug.trim()) inspect.mutate(slug);
        }}
      >
        <input
          value={slug}
          onChange={(event) => setSlug(event.target.value)}
          placeholder="e.g. machine-learning or a full Coursera URL"
          aria-label="Course slug or URL"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
        />
        <button className="btn-primary" type="submit" disabled={inspect.isPending}>
          {inspect.isPending ? 'Checking…' : 'Inspect'}
        </button>
      </form>

      {inspect.isPending ? <div className="mt-6"><Spinner label="Looking up slug…" /></div> : null}
      {inspect.isError ? <div className="mt-6"><ErrorPanel error={inspect.error} retry={() => inspect.mutate(slug)} /></div> : null}

      {inspect.data ? <InspectResult data={inspect.data} selected={selected} setSelected={setSelected} onDownload={() => downloadSelection(inspect.data)} pending={download.isPending} settings={settings.data} /> : null}

      {download.data ? (
        <p className="mt-4 text-sm text-emerald-700 dark:text-emerald-400">
          {download.data.filter((entry) => entry.status === 'fulfilled').length} download job(s) created ·{' '}
          {download.data.filter((entry) => entry.status === 'rejected').length} failed. See Active Downloads.
        </p>
      ) : null}
    </div>
  );
}

function InspectResult({
  data,
  selected,
  setSelected,
  onDownload,
  pending,
  settings,
}: {
  data: Inspection;
  selected: Set<string>;
  setSelected: (next: Set<string>) => void;
  onDownload: () => void;
  pending: boolean;
  settings: Settings | undefined;
}) {
  return (
    <div className="card mt-6 p-5">
      <div className="flex items-start gap-4">
      {/* Poster cache: the server downloads Coursera's cover once, then serves it locally. */}
      <img
        src={`/api/coursera/poster/${encodeURIComponent(data.slug)}?type=${data.type === 'specialization' ? 'program' : 'course'}`}
        alt=""
        referrerPolicy="no-referrer"
        className="h-24 w-40 shrink-0 rounded-lg object-cover"
        onError={(event) => { (event.currentTarget as HTMLImageElement).style.display = 'none'; }}
      />
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
            {data.type === 'course' ? 'Course' : 'Specialization'}
          </p>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{data.title ?? data.slug}</h2>
          {data.partner_name ? <p className="text-sm text-slate-500 dark:text-slate-400">{data.partner_name}</p> : null}
          {data.description ? <p className="mt-1 line-clamp-3 text-sm text-slate-600 dark:text-slate-400">{data.description}</p> : null}
        </div>
      </div>

      {data.type === 'specialization' ? (
        <div className="mt-4">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">
              Courses ({data.courses.length})
            </p>
            <div className="flex gap-2 text-xs">
              <button
                className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:text-slate-300"
                onClick={() => setSelected(new Set(data.courses.filter((course) => course.slug).map((course) => course.slug)))}
              >
                Select all
              </button>
              <button
                className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:text-slate-300"
                onClick={() => setSelected(new Set())}
              >
                Clear
              </button>
            </div>
          </div>
          <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto">
            {data.courses.map((course, index) => (
              <li key={course.id || index} className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={Boolean(course.slug && selected.has(course.slug))}
                  disabled={!course.slug}
                  onChange={(event) => {
                    if (!course.slug) return;
                    const next = new Set(selected);
                    if (event.target.checked) next.add(course.slug);
                    else next.delete(course.slug);
                    setSelected(next);
                  }}
                />
                <span className={course.slug ? '' : 'text-slate-400 dark:text-slate-600'}>
                  {course.title || 'Course details unavailable — use "Download entire specialization"'}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <button className="btn-primary mt-4 w-full" onClick={onDownload} disabled={pending}>
        {pending ? 'Starting…' : data.type === 'course' ? 'Download course' : 'Download selection (or entire specialization)'}
      </button>
      <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
        Uses your default downloader settings{settings ? ` (${settings.subtitle_languages || 'en'} subtitles${settings.download_quizzes === 'true' ? ', quizzes' : ''})` : ''}.
      </p>
    </div>
  );
}
