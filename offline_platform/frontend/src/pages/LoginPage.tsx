import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { cancelLogin, fetchAuthStatus, startLogin, type AuthStatus } from '../api';
import { ErrorPanel } from '../components/ui';

const phaseMessages: Record<string, string> = {
  opening: 'Opening the Coursera login window…',
  waiting: 'Waiting for you to sign in — complete any MFA or verification in the window that opened.',
  verifying: 'Verifying your Coursera session…',
  success: 'Connected to Coursera.',
};

export function LoginPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const auth = useQuery<AuthStatus>({
    queryKey: ['auth'],
    // Validating mode: the backend serves cached verdicts (invalidated whenever the cookie
    // file changes), so this reflects the real connection state and redirects on success.
    queryFn: () => fetchAuthStatus(true),
  });

  const login = useMutation({
    mutationFn: startLogin,
    onSuccess: (data) => queryClient.setQueryData(['auth'], data),
  });

  const cancel = useMutation({
    mutationFn: cancelLogin,
    onSuccess: (data) => queryClient.setQueryData(['auth'], data),
  });

  // Poll while a login flow is running; redirect as soon as the session is validated.
  const inFlight = auth.data?.login_in_progress ?? false;
  useEffect(() => {
    if (!inFlight) return;
    const timer = setInterval(() => {
      void queryClient.invalidateQueries({ queryKey: ['auth'] });
    }, 1500);
    return () => clearInterval(timer);
  }, [inFlight, queryClient]);

  useEffect(() => {
    if (auth.data?.authenticated) {
      void queryClient.invalidateQueries({ queryKey: ['coursera', 'enrolled'] });
      navigate('/my-courses', { replace: true });
    }
  }, [auth.data?.authenticated, navigate, queryClient]);

  const phase = auth.data?.phase ?? 'idle';
  const busy = phase === 'opening' || phase === 'waiting' || phase === 'verifying';
  const error = auth.data?.login_error ?? (auth.data?.error && !auth.data.cookies_exists ? auth.data.error : null);

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col items-center px-4 py-12 sm:px-6">
      <div className="flex items-center gap-3">
        <span className="grid h-12 w-12 place-items-center rounded-xl bg-brand-600 text-lg font-bold text-white">OC</span>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">Coursera Offline</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Download and learn Coursera courses offline.</p>
        </div>
      </div>

      <div className="card mt-8 w-full p-6">
        <div className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              auth.data?.authenticated
                ? 'bg-emerald-500'
                : busy
                  ? 'bg-blue-500 animate-pulse'
                  : auth.data?.cookies_exists
                    ? 'bg-amber-500'
                    : 'bg-slate-400'
            }`}
            aria-hidden
          />
          {auth.data?.authenticated
            ? `Connected${auth.data.user_id ? ` — user ${auth.data.user_id}` : ''}`
            : auth.data?.cookies_exists
              ? 'Stored session exists but is not valid — reconnect to Coursera.'
              : 'Coursera is not connected on this device.'}
        </div>

        {auth.data?.validated_at ? (
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Last validated: {new Date(auth.data.validated_at).toLocaleString()}
          </p>
        ) : null}

        {!busy ? (
          <>
            <button
              className="btn-primary mt-5 w-full"
              onClick={() => login.mutate()}
              disabled={login.isPending}
            >
              {auth.data?.cookies_exists ? 'Reconnect to Coursera' : 'Login to Coursera'}
            </button>
            <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
              A secure browser window opens at coursera.org. Sign in normally (including any MFA) — the
              application picks up the session automatically. Your password never passes through this app.
            </p>
          </>
        ) : (
          <>
            <div className="mt-5 rounded-lg border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900 dark:border-blue-800 dark:bg-blue-950 dark:text-blue-200">
              <p className="flex items-center gap-2 font-medium">
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-blue-300 border-t-blue-600" aria-hidden />
                {phaseMessages[phase] ?? 'Working…'}
              </p>
              {phase === 'waiting' ? (
                <p className="mt-2 text-xs">
                  The Coursera login window is open on your desktop. It closes automatically once the
                  session is detected (timeout after 6 minutes).
                </p>
              ) : null}
            </div>
            <button
              className="btn-secondary mt-4 w-full"
              onClick={() => cancel.mutate()}
              disabled={cancel.isPending}
            >
              {cancel.isPending ? 'Cancelling…' : 'Cancel login'}
            </button>
          </>
        )}

        {phase === 'failed' && error ? (
          <div className="mt-4">
            <ErrorPanel error={new Error(error)} retry={() => login.mutate()} />
          </div>
        ) : null}

        {phase === 'cancelled' ? (
          <p className="mt-4 rounded-lg bg-slate-100 p-3 text-sm text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            Login cancelled. You can try again at any time.
          </p>
        ) : null}
      </div>

      <p className="mt-6 text-xs text-slate-500 dark:text-slate-400">
        Not now?{' '}
        <Link to="/my-courses" className="underline">
          Continue with downloaded courses only
        </Link>{' '}
        — offline learning never requires a Coursera connection.
      </p>
    </div>
  );
}
