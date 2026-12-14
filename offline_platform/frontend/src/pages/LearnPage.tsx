import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { fetchCourse, saveLessonProgress, type Lesson } from '../api';
import { LessonView } from '../components/LessonView';
import { ErrorPanel, LessonTypeIcon, ProgressBar, Spinner } from '../components/ui';
import { groupLessons } from '../lib/lessonGroups';

export function LearnPage() {
  const { courseId = '', lessonId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const touched = useRef<Set<number>>(new Set());

  const course = useQuery({
    queryKey: ['course', courseId],
    queryFn: () => fetchCourse(courseId),
    enabled: Boolean(courseId),
  });

  const lessons = useMemo<Lesson[]>(
    () => (course.data ? course.data.modules.flatMap((module) => module.lessons) : []),
    [course.data],
  );
  const activeLesson = lessons.find((lesson) => String(lesson.id) === lessonId);
  const [openModules, setOpenModules] = useState<Set<number>>(new Set());

  const completion = useMutation({
    mutationFn: ({ id, completed }: { id: number; completed: boolean }) =>
      saveLessonProgress(id, { completed }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['course', courseId] });
      void queryClient.invalidateQueries({ queryKey: ['courses'] });
    },
  });

  const position = useMutation({
    mutationFn: ({ id, seconds }: { id: number; seconds: number }) =>
      saveLessonProgress(id, { position_seconds: Math.max(0, Math.round(seconds * 100) / 100) }),
  });

  const savePosition = useCallback(
    (seconds: number) => {
      if (!activeLesson) return;
      position.mutate({ id: activeLesson.id, seconds });
    },
    [activeLesson, position],
  );

  useEffect(() => {
    if (!activeLesson) return;
    if (touched.current.has(activeLesson.id)) return;
    touched.current.add(activeLesson.id);
    saveLessonProgress(activeLesson.id, {}).then(() => {
      void queryClient.invalidateQueries({ queryKey: ['course', courseId] });
    }).catch(() => undefined);
  }, [activeLesson, courseId, queryClient]);

  useEffect(() => {
    if (!course.data || activeLesson || lessons.length === 0) return;
    const last = course.data.last_lesson_id
      ? lessons.find((lesson) => lesson.id === course.data?.last_lesson_id)
      : undefined;
    // Continue learning: prefer the next incomplete lesson when the last active
    // lesson is already completed, so reopening never lands on a finished lesson.
    let target = last?.progress.completed
      ? lessons.find((lesson) => lesson.available && !lesson.progress.completed)
      : last;
    const first = lessons.find((lesson) => lesson.available) ?? lessons[0];
    target = target ?? first;
    navigate(`/courses/${courseId}/learn/${target.id}`, { replace: true });
  }, [activeLesson, course.data, courseId, lessons, navigate]);

  useEffect(() => {
    if (activeLesson) {
      setOpenModules((current) => new Set(current).add(activeLesson.module_id));
      window.scrollTo({ top: 0 });
    }
  }, [activeLesson]);

  if (course.isLoading) return <div className="mx-auto max-w-4xl px-4 py-8"><Spinner /></div>;
  if (course.isError) return <div className="mx-auto max-w-4xl px-4 py-8"><ErrorPanel error={course.error} retry={() => course.refetch()} /></div>;
  if (!course.data) return null;

  const data = course.data;
  const index = activeLesson ? lessons.findIndex((lesson) => lesson.id === activeLesson.id) : -1;
  const previous = index > 0 ? lessons[index - 1] : null;
  const next = index >= 0 && index < lessons.length - 1 ? lessons[index + 1] : null;
  const activeModule = data.modules.find((module) => module.id === activeLesson?.module_id);

  const toggleModule = (moduleId: number) => {
    setOpenModules((current) => {
      const updated = new Set(current);
      if (updated.has(moduleId)) updated.delete(moduleId);
      else updated.add(moduleId);
      return updated;
    });
  };

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] flex-col">
      <div className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex w-full max-w-[1500px] items-center gap-3 px-4 py-2.5 sm:px-6">
          <Link to={`/courses/${data.id}`} className="btn-secondary !px-2.5 !py-1.5 text-xs lg:hidden">Course</Link>
          <button
            className="btn-secondary !px-2.5 !py-1.5 text-xs lg:hidden"
            onClick={() => setSidebarOpen((open) => !open)}
            aria-expanded={sidebarOpen}
            aria-controls="lesson-sidebar"
          >
            {sidebarOpen ? 'Hide lessons' : 'Lessons'}
          </button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{data.title}</p>
            {activeModule ? (
              <p className="truncate text-xs text-slate-500">Module {activeModule.position} · {activeModule.title}</p>
            ) : null}
          </div>
          <div className="hidden w-40 sm:block">
            <ProgressBar value={data.progress_percent} />
          </div>
          <span className="text-xs font-medium text-slate-500">{Math.round(data.progress_percent)}%</span>
          <Link to={`/courses/${data.id}`} className="hidden text-sm font-medium text-brand-700 hover:underline lg:block">
            Course overview
          </Link>
        </div>
      </div>

      <div className="mx-auto flex w-full max-w-[1500px] flex-1 items-stretch">
        <aside
          id="lesson-sidebar"
          className={`${
            sidebarOpen ? 'fixed inset-x-0 top-[7.5rem] z-30 block max-h-[70vh] overflow-auto border-b border-slate-200 bg-white shadow-xl lg:static lg:z-auto lg:max-h-none lg:border-b-0 lg:shadow-none' : 'hidden'
          } w-full shrink-0 border-r border-slate-200 bg-white lg:block lg:w-[340px]`}
        >
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Course content</p>
            <button className="text-xs text-slate-500 hover:text-slate-800" onClick={() => setOpenModules(new Set(data.modules.map((module) => module.id)))}>
              Expand all
            </button>
          </div>
          <nav aria-label="Lessons" className="pb-16">
            {data.modules.map((module) => {
              const open = openModules.has(module.id);
              const completed = module.lessons.filter((lesson) => lesson.progress.completed).length;
              return (
                <div key={module.id} className="border-b border-slate-100">
                  <button
                    className="flex w-full items-start justify-between gap-3 px-4 py-3 text-left hover:bg-slate-50"
                    onClick={() => toggleModule(module.id)}
                    aria-expanded={open}
                  >
                    <span className="min-w-0">
                      <span className="block text-[11px] uppercase tracking-wide text-slate-400">Module {module.position}</span>
                      <span className="mt-0.5 block text-sm font-medium leading-snug text-slate-800">{module.title}</span>
                      <span className="mt-1 block text-[11px] text-slate-400">{completed}/{module.lessons.length} done</span>
                    </span>
                    <svg className={`mt-1 h-4 w-4 shrink-0 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`} viewBox="0 0 20 20" fill="currentColor" aria-hidden>
                      <path d="M5.3 7.3a1 1 0 0 1 1.4 0L10 10.6l3.3-3.3a1 1 0 1 1 1.4 1.4l-4 4a1 1 0 0 1-1.4 0l-4-4a1 1 0 0 1 0-1.4Z" />
                    </svg>
                  </button>
                  {open ? (
                    <div className="pb-2">
                      {groupLessons(module.lessons).map((group, groupIndex) => (
                        <div key={`${module.id}-${groupIndex}-${group.title}`}>
                          {group.title ? (
                            <p className="px-4 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                              {group.title}
                            </p>
                          ) : null}
                          <ol>
                            {group.lessons.map((lesson) => {
                              const active = lesson.id === activeLesson?.id;
                              return (
                                <li key={lesson.id}>
                                  <Link
                                    to={`/courses/${data.id}/learn/${lesson.id}`}
                                    onClick={() => setSidebarOpen(false)}
                                    className={`flex items-start gap-2.5 px-4 py-2 text-sm ${
                                      active ? 'border-l-2 border-brand-700 bg-brand-50 font-medium text-brand-900' : 'border-l-2 border-transparent text-slate-600 hover:bg-slate-50'
                                    }`}
                                    aria-current={active ? 'page' : undefined}
                                  >
                                    <span className={`mt-0.5 ${lesson.progress.completed ? 'text-emerald-500' : lesson.available ? 'text-slate-400' : 'text-rose-400'}`}>
                                      <LessonTypeIcon type={lesson.lesson_type} />
                                    </span>
                                    <span className="min-w-0 flex-1 leading-snug">{lesson.title}</span>
                                    {lesson.progress.completed ? (
                                      <svg className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
                                        <path d="M16.7 5.3a1 1 0 0 1 0 1.4l-7.5 7.5a1 1 0 0 1-1.4 0L3.3 9.7a1 1 0 1 1 1.4-1.4l3.8 3.8 6.8-6.8a1 1 0 0 1 1.4 0Z" />
                                      </svg>
                                    ) : null}
                                  </Link>
                                </li>
                              );
                            })}
                          </ol>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </nav>
        </aside>

        {sidebarOpen ? (
          <button className="fixed inset-0 top-[7.5rem] z-20 bg-slate-900/20 lg:hidden" aria-label="Close lesson list" onClick={() => setSidebarOpen(false)} />
        ) : null}

        <main className="min-w-0 flex-1 bg-white">
          <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-8">
            {activeLesson ? (
              <LessonView
                key={activeLesson.id}
                lesson={activeLesson}
                courseId={data.id}
                onSavePosition={savePosition}
                onCompleted={() => completion.mutate({ id: activeLesson.id, completed: true })}
                onToggleComplete={(completed) => completion.mutate({ id: activeLesson.id, completed })}
                saving={completion.isPending}
              />
            ) : (
              <p className="text-sm text-slate-500">Select a lesson to begin.</p>
            )}

            <div className="mt-12 flex items-center justify-between gap-4 border-t border-slate-200 pt-5">
              {previous ? (
                <Link to={`/courses/${data.id}/learn/${previous.id}`} className="btn-secondary max-w-[45%]">
                  <span className="truncate">← {previous.title}</span>
                </Link>
              ) : <span />}
              {next ? (
                <Link to={`/courses/${data.id}/learn/${next.id}`} className="btn-primary max-w-[45%]">
                  <span className="truncate">{next.title} →</span>
                </Link>
              ) : (
                <Link to={`/courses/${data.id}`} className="btn-secondary">Back to course</Link>
              )}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
