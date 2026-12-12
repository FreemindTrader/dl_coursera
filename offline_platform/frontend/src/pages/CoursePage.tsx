import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { fetchCourse, type Lesson } from '../api';
import { groupLessons } from '../lib/lessonGroups';
import { CourseThumb, ErrorPanel, ProgressBar, Spinner, TypeBadge } from '../components/ui';

export function CoursePage() {
  const { courseId = '' } = useParams();
  const course = useQuery({
    queryKey: ['course', courseId],
    queryFn: () => fetchCourse(courseId),
    enabled: Boolean(courseId),
  });

  if (course.isLoading) return <div className="mx-auto max-w-5xl px-4 py-8"><Spinner /></div>;
  if (course.isError) return <div className="mx-auto max-w-5xl px-4 py-8"><ErrorPanel error={course.error} retry={() => course.refetch()} /></div>;
  if (!course.data) return null;

  const data = course.data;
  const allLessons: Lesson[] = data.modules.flatMap((module) => module.lessons);
  const resume = data.last_lesson_id
    ? allLessons.find((lesson) => lesson.id === data.last_lesson_id)
    : undefined;
  const firstAvailable = allLessons.find((lesson) => lesson.available);
  const targetLesson = resume ?? firstAvailable ?? allLessons[0];
  const resumeLink = targetLesson ? `/courses/${data.id}/learn/${targetLesson.id}` : `/courses/${data.id}`;

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6">
      <Link to="/" className="text-sm font-medium text-brand-700 hover:underline">← Back to library</Link>

      <section className="mt-5 grid gap-8 lg:grid-cols-[320px,1fr]">
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-100 shadow-card">
          <div className="aspect-square">
            <CourseThumb course={data} />
          </div>
        </div>
        <div>
          {data.collection_title ? (
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{data.collection_title}</p>
          ) : (
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Course</p>
          )}
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">{data.title}</h1>
          {data.description ? (
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-600">{data.description}</p>
          ) : null}

          <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-2 text-sm">
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-400">Modules</dt>
              <dd className="font-medium text-slate-800">{data.module_count}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-400">Lessons</dt>
              <dd className="font-medium text-slate-800">{data.group_count || data.lesson_count}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-400">Completed</dt>
              <dd className="font-medium text-slate-800">{data.completed_count}</dd>
            </div>
          </dl>

          <div className="mt-6 max-w-md">
            <div className="mb-1 flex items-center justify-between text-xs text-slate-500">
              <span>Course progress</span>
              <span>{Math.round(data.progress_percent)}%</span>
            </div>
            <ProgressBar value={data.progress_percent} />
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Link to={resumeLink} className="btn-primary" aria-disabled={!targetLesson}>
              {data.completed_count > 0 || data.last_lesson_id ? 'Resume learning' : 'Start learning'}
            </Link>
            {data.source_url ? (
              <a className="btn-secondary" href={data.source_url} target="_blank" rel="noreferrer noopener">
                Coursera page
              </a>
            ) : null}
          </div>
        </div>
      </section>

      <section className="mt-12">
        <h2 className="text-lg font-semibold text-slate-900">Course content</h2>
        <div className="mt-4 divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white">
          {data.modules.map((module) => {
            const groups = groupLessons(module.lessons);
            const lessonGroups = groups.filter((group) => group.title).length;
            return (
              <details key={module.id} className="group" open={module.position === 1}>
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 hover:bg-slate-50">
                  <div className="min-w-0">
                    <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Module {module.position}</p>
                    <p className="truncate text-sm font-semibold text-slate-900">{module.title}</p>
                  </div>
                  <span className="shrink-0 text-xs text-slate-500">
                    {lessonGroups ? `${lessonGroups} lessons` : `${module.lessons.length} lessons`}
                  </span>
                </summary>
                <div className="border-t border-slate-100 px-5 py-2">
                  {groups.map((group, groupIndex) => (
                    <div key={`${module.id}-${groupIndex}-${group.title}`} className={groupIndex > 0 ? 'mt-1' : ''}>
                      {group.title ? (
                        <p className="px-2 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                          {group.title}
                        </p>
                      ) : null}
                      <ol>
                        {group.lessons.map((lesson) => (
                          <li key={lesson.id}>
                            <Link
                              to={`/courses/${data.id}/learn/${lesson.id}`}
                              className="flex items-center justify-between gap-3 rounded-md px-2 py-2 text-sm hover:bg-slate-50"
                            >
                              <span className="flex min-w-0 items-center gap-2">
                                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${lesson.progress.completed ? 'bg-emerald-500' : 'bg-slate-300'}`} />
                                <span className={`truncate ${lesson.available ? 'text-slate-700' : 'text-slate-400'}`}>{lesson.title}</span>
                              </span>
                              <span className="flex shrink-0 items-center gap-2">
                                {!lesson.available ? <TypeBadge type="unavailable" /> : <TypeBadge type={lesson.lesson_type} />}
                                {lesson.progress.completed ? <span className="text-[11px] font-medium text-emerald-600">Done</span> : null}
                              </span>
                            </Link>
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
                </div>
              </details>
            );
          })}
        </div>
      </section>
    </div>
  );
}
