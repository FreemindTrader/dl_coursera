import { useQuery } from '@tanstack/react-query';
import { NavLink, Outlet } from 'react-router-dom';
import type { Health } from '../api';
import { apiGet } from '../api';
import { ThemeToggle } from './ThemeToggle';

const links = [
  { to: '/', label: 'Library', end: true },
  { to: '/my-courses', label: 'My Courses' },
  { to: '/slug-dl', label: 'Course Slug DL' },
  { to: '/downloads', label: 'Active Downloads' },
  { to: '/settings', label: 'Settings' },
];

export function AppShell() {
  const health = useQuery<Health>({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/api/health'),
    refetchInterval: 30_000,
    retry: 1,
  });

  return (
    <div className="flex min-h-full flex-col">
      <header className="border-b border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex h-14 w-full max-w-7xl items-center gap-6 px-4 sm:px-6">
          <NavLink to="/" className="flex items-center gap-2 text-brand-800 dark:text-brand-300">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-700 text-sm font-bold text-white">OC</span>
            <span className="text-base font-semibold tracking-tight">Offline Coursera</span>
          </NavLink>
          <nav className="flex items-center gap-1 text-sm font-medium" aria-label="Main">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.end}
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 transition-colors ${
                    isActive
                      ? 'bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100'
                  }`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span
              className={`h-2 w-2 rounded-full ${health.data?.status === 'ok' ? 'bg-emerald-500' : 'bg-amber-500'}`}
              aria-hidden
            />
            {health.isLoading ? 'Connecting…' : health.data ? `Offline · v${health.data.version}` : 'Backend offline'}
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  );
}
