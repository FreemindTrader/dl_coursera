import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import type { AuthStatus, Health } from '../api';
import { apiGet, cancelLogin, fetchAuthStatus, logoutCoursera } from '../api';
import { ThemeToggle } from './ThemeToggle';

const links = [
  { to: '/my-courses', label: 'My Courses', end: false, icon: 'M10 13.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z' },
  { to: '/slug-dl', label: 'Course Slug DL', end: false, icon: 'M5 6h10M5 10h10M5 14h6' },
  { to: '/downloads', label: 'Active Downloads', end: false, icon: 'M10 4v8m0 0 3-3m-3 3-3-3M5 16h10' },
  { to: '/settings', label: 'Settings', end: false, icon: 'M10 7.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z' },
  { to: '/', label: 'Library', end: true, icon: 'M4 6h12M4 10h12M4 14h12' },
];

function NavIcon({ path }: { path: string }) {
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden>
      <circle cx="10" cy="10" r="7.25" opacity=".35" />
      <path d={path} />
    </svg>
  );
}

function AccountArea() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const auth = useQuery<AuthStatus>({
    queryKey: ['auth'],
    queryFn: () => fetchAuthStatus(true),
    refetchInterval: 10_000,
  });

  const logout = useMutation({
    mutationFn: logoutCoursera,
    onSuccess: (data) => {
      queryClient.setQueryData(['auth'], data);
      void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
      void queryClient.invalidateQueries({ queryKey: ['courses'] });
    },
  });

  if (auth.isLoading) {
    return <p className="px-3 py-2 text-xs text-slate-500 dark:text-slate-400">Checking account…</p>;
  }

  const status = auth.data;
  if (!status) return null;

  if (status.login_in_progress || status.phase === 'success') {
    return (
      <div className="rounded-lg bg-brand-50 px-3 py-2 text-xs text-brand-800 dark:bg-brand-900/40 dark:text-brand-200">
        {status.phase === 'verifying'
          ? 'Verifying your Coursera session…'
          : status.phase === 'success'
            ? 'Login successful'
            : 'Waiting for you to sign in…'}
        <button className="mt-1 block text-[11px] underline" onClick={() => { void cancelAndRefresh(queryClient); }}>
          Cancel
        </button>
      </div>
    );
  }

  if (status.authenticated) {
    return (
      <div className="rounded-lg bg-slate-100 px-3 py-2 dark:bg-slate-800">
        <p className="flex items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
          <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
          Coursera connected
        </p>
        {status.user_id ? (
          <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">User {status.user_id}</p>
        ) : null}
        <div className="mt-2 flex gap-2 text-[11px]">
          <button
            className="rounded border border-slate-300 px-2 py-0.5 text-slate-600 hover:bg-slate-200 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700"
            onClick={() => logout.mutate()}
            disabled={logout.isPending}
          >
            {logout.isPending ? 'Logging out…' : 'Logout'}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-lg bg-slate-100 px-3 py-2 dark:bg-slate-800">
      <p className="flex items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
        <span className={`h-2 w-2 rounded-full ${status.cookies_exists ? 'bg-amber-500' : 'bg-slate-400'}`} aria-hidden />
        {status.cookies_exists ? 'Session expired' : 'Not connected'}
      </p>
      <button className="btn-primary mt-2 w-full !px-2 !py-1 text-xs" onClick={() => navigate('/login')}>
        {status.cookies_exists ? 'Reconnect to Coursera' : 'Login to Coursera'}
      </button>
    </div>
  );
}

async function cancelAndRefresh(queryClient: ReturnType<typeof useQueryClient>) {
  const data = await cancelLogin();
  queryClient.setQueryData(['auth'], data);
}

export function AppShell() {
  const health = useQuery<Health>({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/api/health'),
    refetchInterval: 30_000,
    retry: 1,
  });

  return (
    <div className="flex min-h-full">
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-slate-200 bg-slate-900 px-3 py-4 text-slate-100 md:flex dark:border-slate-800 dark:bg-slate-900">
        <NavLink to="/my-courses" className="mb-6 flex items-center gap-2 px-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-brand-600 text-sm font-bold text-white">OC</span>
          <span>
            <span className="block text-sm font-semibold leading-tight">Coursera</span>
            <span className="block text-[11px] font-medium text-slate-400">Offline Platform</span>
          </span>
        </NavLink>
        <nav className="flex flex-col gap-1" aria-label="Main">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-brand-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <NavIcon path={link.icon} />
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-3">
          <AccountArea />
          <div className="flex items-center justify-between px-3 text-[11px] text-slate-400">
            <span className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${health.data?.status === 'ok' ? 'bg-emerald-500' : 'bg-amber-500'}`}
                aria-hidden
              />
              {health.isLoading ? 'Connecting…' : health.data ? `v${health.data.version}` : 'Backend offline'}
            </span>
            <ThemeToggle />
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-2 md:hidden dark:border-slate-800 dark:bg-slate-900">
          <NavLink to="/my-courses" className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 text-sm font-bold text-white">OC</span>
            <span className="text-sm font-semibold">Coursera Offline</span>
          </NavLink>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 text-sm md:hidden dark:border-slate-800 dark:bg-slate-900" aria-label="Mobile">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-md px-3 py-1.5 font-medium ${
                  isActive
                    ? 'bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                }`
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
