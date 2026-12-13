import { Link, useNavigate } from 'react-router-dom';
import { stateLabels, type CourseCard, type CourseCardState } from '../lib/courseStates';

const badgeTones: Record<CourseCardState, string> = {
  available: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  downloading: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300',
  preparing: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
  failed: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  'not-started': 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  'in-progress': 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  completed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
};

function bar(progress: number, color: string) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
      <div
        className={`h-full rounded-full ${color} transition-[width] duration-500`}
        style={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
      />
    </div>
  );
}

function Thumb({ card }: { card: CourseCard }) {
  const to = card.local_course_id ? `/courses/${card.local_course_id}` : undefined;
  const initials = card.title.split(/\s+/).slice(0, 3).map((word) => word[0]?.toUpperCase()).join('') || 'C';
  // Local artwork when present; otherwise the server-side poster cache
  // (downloaded once from Coursera, then served locally). 404 falls back to initials.
  const src = card.photo_url ?? `/api/coursera/poster/${encodeURIComponent(card.slug)}`;
  const body = (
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
  );
  return (
    <div className="block aspect-[16/9] overflow-hidden bg-slate-100 dark:bg-slate-800">
      {to ? <Link to={to}>{body}</Link> : body}
    </div>
  );
}

export function DashboardCard({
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
          <button className="btn-primary w-full" onClick={() => onDownload(card.slug)}>
            Download
          </button>
        );
      case 'downloading':
        return (
          <button
            className="btn-secondary w-full"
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
            className="btn-primary w-full"
            onClick={() => card.job_id && onRetry(card.job_id)}
          >
            Retry download
          </button>
        );
      case 'not-started':
        return (
          <button
            className="btn-primary w-full"
            onClick={() => navigate(learnHref)}
            disabled={!card.local_course_id}
          >
            Start Learning
          </button>
        );
      case 'in-progress':
        return (
          <button
            className="btn-primary w-full"
            onClick={() => navigate(learnHref)}
            disabled={!card.local_course_id}
          >
            Continue Learning
          </button>
        );
      case 'completed':
        return (
          <button
            className="btn-primary w-full"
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
            <div className="mt-2 flex items-center gap-2">
              {bar(card.download_progress, 'bg-blue-500')}
              <span className="w-9 text-right text-xs font-medium text-slate-500 dark:text-slate-400">
                {Math.round(card.download_progress)}%
              </span>
            </div>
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
            <div className="mt-2 flex items-center gap-2">
              {bar(card.learning_progress, 'bg-emerald-500')}
              <span className="w-9 text-right text-xs font-medium text-slate-500 dark:text-slate-400">
                {Math.round(card.learning_progress)}%
              </span>
            </div>
          </>
        ) : null}

        {card.state === 'failed' && card.job_message ? (
          <p className="mt-3 text-xs text-rose-700 dark:text-rose-400">{card.job_message}</p>
        ) : null}

        {/* Bottom-anchored: keeps Download / Start / Continue / Review aligned across cards. */}
        <div className="mt-auto space-y-2 pt-4">
          {card.state === 'preparing' ? (
            <Link to="/downloads" className="btn-secondary w-full">
              View import status
            </Link>
          ) : null}
          {action}
        </div>
      </div>
    </article>
  );
}
