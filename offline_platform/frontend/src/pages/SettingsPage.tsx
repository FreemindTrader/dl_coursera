import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  fetchAuthStatus,
  fetchSettings,
  importCourseraCookies,
  logoutCoursera,
  rescanLibrary,
  saveSettings,
  validateAuth,
  type AuthStatus,
  type Settings,
} from '../api';
import { ErrorPanel, Spinner } from '../components/ui';

type Editable = Pick<
  Settings,
  | 'library_root'
  | 'media_root'
  | 'cookies_path'
  | 'download_dir'
  | 'subtitle_languages'
  | 'download_quizzes'
  | 'download_reading_audio'
  | 'playback_speed'
>;

export function SettingsPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const settings = useQuery({ queryKey: ['settings'], queryFn: fetchSettings });
  const session = useQuery<AuthStatus>({
    queryKey: ['auth'],
    queryFn: () => fetchAuthStatus(true),
    refetchInterval: 15_000,
  });
  const [form, setForm] = useState<Editable | null>(null);
  const [cookieText, setCookieText] = useState('');

  useEffect(() => {
    if (settings.data) {
      const { library_root, media_root, cookies_path, download_dir, subtitle_languages, download_quizzes, download_reading_audio, playback_speed } = settings.data;
      setForm({ library_root, media_root, cookies_path, download_dir, subtitle_languages, download_quizzes, download_reading_audio, playback_speed });
    }
  }, [settings.data]);

  const save = useMutation({
    mutationFn: (values: Editable) => saveSettings(values),
    onSuccess: (data) => {
      queryClient.setQueryData(['settings'], data);
      localStorage.setItem('oc-playback-speed', data.playback_speed);
      void queryClient.invalidateQueries({ queryKey: ['health'] });
    },
  });

  const rescan = useMutation({
    mutationFn: rescanLibrary,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['courses'] });
      void queryClient.invalidateQueries({ queryKey: ['health'] });
    },
  });

  const importCookies = useMutation({
    mutationFn: (content: string) => importCourseraCookies(content),
    onSuccess: () => {
      setCookieText('');
      void queryClient.invalidateQueries({ queryKey: ['auth'] });
    },
  });

  const logout = useMutation({
    mutationFn: logoutCoursera,
    onSuccess: (data: AuthStatus) => {
      queryClient.setQueryData(['auth'], data);
      void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
    },
  });

  if (settings.isLoading || !form) return <div className="mx-auto max-w-3xl px-4 py-8"><Spinner /></div>;
  if (settings.isError) return <div className="mx-auto max-w-3xl px-4 py-8"><ErrorPanel error={settings.error} retry={() => settings.refetch()} /></div>;

  const update = (key: keyof Editable, value: string) => setForm({ ...form, [key]: value });

  const field = (key: keyof Editable, label: string, hint?: string) => (
    <div>
      <label className="block text-sm font-medium text-slate-700" htmlFor={key}>{label}</label>
      <input
        id={key}
        value={form[key]}
        onChange={(event) => update(key, event.target.value)}
        className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
      />
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
      <p className="mt-1 text-sm text-slate-600">Local paths and defaults. Nothing is uploaded.</p>

      <form
        className="card mt-6 space-y-5 p-5"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(form);
        }}
      >
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Library</h2>
        {field('library_root', 'Library root', 'Folder scanned for downloaded Coursera archives.')}
        {field('media_root', 'Media library root', 'Optional Jellyfin/Plex export used for artwork.')}
        {field('download_dir', 'Default download directory', 'Must be inside the library root.')}

        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Downloader</h2>
        {field('cookies_path', 'Cookies file path', 'Only the path is stored. The file contents are never read by the API.')}
        <p className={`text-xs ${settings.data?.cookies_exists ? 'text-emerald-700' : 'text-amber-700'}`}>
          {settings.data?.cookies_exists ? 'Cookies file is present.' : 'Cookies file is not present; downloads will fail.'}
        </p>
        {field('subtitle_languages', 'Default subtitle languages', 'Comma-separated, for example en,zh-CN.')}
        <div className="flex flex-wrap gap-5 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.download_quizzes === 'true'}
              onChange={(event) => update('download_quizzes', event.target.checked ? 'true' : 'false')}
            />
            Download quizzes by default
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.download_reading_audio === 'true'}
              onChange={(event) => update('download_reading_audio', event.target.checked ? 'true' : 'false')}
            />
            Download reading narration by default
          </label>
        </div>

        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Playback</h2>
        <div>
          <label className="block text-sm font-medium text-slate-700" htmlFor="playback_speed">Default playback speed</label>
          <select
            id="playback_speed"
            value={form.playback_speed}
            onChange={(event) => update('playback_speed', event.target.value)}
            className="mt-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {['0.75', '1.0', '1.25', '1.5', '2.0'].map((speed) => (
              <option key={speed} value={speed}>{speed}×</option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
          <button className="btn-primary" type="submit" disabled={save.isPending}>
            {save.isPending ? 'Saving…' : 'Save settings'}
          </button>
          <button className="btn-secondary" type="button" onClick={() => rescan.mutate()} disabled={rescan.isPending}>
            {rescan.isPending ? 'Scanning…' : 'Rescan library now'}
          </button>
          {save.isSuccess ? <span className="text-xs text-emerald-700">Saved.</span> : null}
        </div>
        {save.isError ? <ErrorPanel error={save.error} /> : null}
        {rescan.isSuccess ? (
          <p className="text-xs text-slate-600">
            Imported {rescan.data.courses} courses and {rescan.data.lessons} lessons.
          </p>
        ) : null}
        {rescan.isError ? <ErrorPanel error={rescan.error} /> : null}
      </form>

      <section className="card mt-6 space-y-4 p-5">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Coursera account</h2>
        {session.data ? (
          <div>
            <p className={`text-sm font-medium ${session.data.authenticated ? 'text-emerald-700' : 'text-amber-700'}`}>
              {session.data.login_in_progress
                ? 'Login in progress…'
                : session.data.authenticated
                  ? `Connected${session.data.user_id ? ` — user ${session.data.user_id}` : ''}`
                  : (session.data.error ?? 'Not connected.')}
            </p>
            {session.data.validated_at ? (
              <p className="mt-1 text-xs text-slate-500">
                Last validated: {new Date(session.data.validated_at).toLocaleString()}
              </p>
            ) : null}
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="btn-primary" onClick={() => navigate('/login')} disabled={session.data.login_in_progress}>
                {session.data.cookies_exists && !session.data.authenticated ? 'Reconnect to Coursera' : session.data.authenticated ? 'Login again (switch account)' : 'Login to Coursera'}
              </button>
              {session.data.authenticated ? (
                <button className="btn-secondary" onClick={() => logout.mutate()} disabled={logout.isPending}>
                  {logout.isPending ? 'Logging out…' : 'Logout'}
                </button>
              ) : null}
              <button
                className="btn-secondary"
                onClick={() => validateAuth().then((data) => queryClient.setQueryData(['auth'], data))}
                disabled={!session.data.cookies_exists}
              >
                Validate session now
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Logout removes the stored session on this device only; it does not sign you out of coursera.org.
              Downloaded courses and learning progress are kept.
            </p>
          </div>
        ) : (
          <Spinner label="Checking account…" />
        )}
        {logout.isError ? <ErrorPanel error={logout.error} /> : null}

        <details className="mt-2">
          <summary className="cursor-pointer text-xs font-medium text-slate-500">
            Advanced: import a cookies file manually (not required with interactive login)
          </summary>
          <div className="mt-2">
            <textarea
              id="cookie-import"
              value={cookieText}
              onChange={(event) => setCookieText(event.target.value)}
              rows={4}
              placeholder="Paste the Netscape cookies file contents or the document.cookie header containing CAUTH."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
            <button
              className="btn-secondary mt-2"
              type="button"
              disabled={!cookieText.trim() || importCookies.isPending}
              onClick={() => importCookies.mutate(cookieText)}
            >
              {importCookies.isPending ? 'Saving…' : 'Save cookies file'}
            </button>
            {importCookies.isError ? <ErrorPanel error={importCookies.error} /> : null}
            <p className="mt-1 text-xs text-slate-500">
              Saved to the cookies file path above. The contents are never displayed or logged after import.
            </p>
          </div>
        </details>
        <p className="text-xs text-slate-500">
          Session metadata lives under the backend data directory (outside Git). See{' '}
          <Link to="/login" className="underline">the login page</Link> for the full workflow.
        </p>
      </section>
    </div>
  );
}
