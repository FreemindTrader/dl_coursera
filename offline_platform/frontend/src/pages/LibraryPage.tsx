import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchCourses, rescanLibrary, type CourseSummary, type Health, type SearchResult } from '../api';
import { apiGet } from '../api';
import { CourseCard, EmptyState, ErrorPanel, Spinner } from '../components/ui';

export function LibraryPage() {
  const [query, setQuery] = useState('');
  const deferredQuery = useDeferredValue(query);
  const queryClient = useQueryClient();

  const health = useQuery<Health>({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/api/health'),
  });

  const courses = useQuery({
    queryKey: ['courses', deferredQuery],
    queryFn: () => fetchCourses(deferredQuery),
  });

  const lessonSearch = useQuery<SearchResult>({
    queryKey: ['search', deferredQuery],
    queryFn: () => apiGet<SearchResult>(`/api/library/search?q=${encodeURIComponent(deferredQuery.trim())}`),
    enabled: deferredQuery.trim().length > 1,
  });

  const importMutation = useMutation({
    mutationFn: () => rescanLibrary(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['courses'] });
      void queryClient.invalidateQueries({ queryKey: ['health'] });
    },
  });

  const groups = useMemo(() => {
    const result: { title: string; courses: CourseSummary[] }[] = [];
    for (const course of courses.data?.courses ?? []) {
      const title = course.collection_title || 'Individual courses';
      const group = result.find((item) => item.title === title);
      if (group) group.courses.push(course);
      else result.push({ title, courses: [course] });
    }
    return result.sort((left, right) => {
      const standalone = (group: { courses: CourseSummary[] }) =>
        group.courses.some((course) => course.collection_title) ? 0 : 1;
      return standalone(left) - standalone(right) || left.title.localeCompare(right.title);
    });
  }, [courses.data]);

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">My courses</h1>
          <p className="mt-1 text-sm text-slate-600">
            {health.data
              ? `Offline library at ${health.data.library_root}`
              : 'Reading your local Coursera library.'}
          </p>
        </div>
        <div className="flex w-full gap-2 sm:w-auto">
          <label className="relative flex-1 sm:w-72">
            <span className="sr-only">Search library</span>
            <svg className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
              <path d="M9 3a6 6 0 1 1-3.7 10.7l-2.3 2.3a1 1 0 1 1-1.4-1.4l2.3-2.3A6 6 0 0 1 9 3Zm0 2a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z" />
            </svg>
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search courses and lessons"
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
          </label>
          <button className="btn-secondary whitespace-nowrap" onClick={() => importMutation.mutate()} disabled={importMutation.isPending}>
            {importMutation.isPending ? 'Scanning…' : 'Refresh library'}
          </button>
        </div>
      </div>

      {importMutation.isSuccess ? (
        <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          Library scanned: {importMutation.data.courses} courses, {importMutation.data.lessons} lessons.
        </p>
      ) : null}
      {importMutation.isError ? (
        <div className="mt-4">
          <ErrorPanel error={importMutation.error} />
        </div>
      ) : null}

      {courses.isLoading ? <Spinner label="Loading courses…" /> : null}
      {courses.isError ? <div className="mt-6"><ErrorPanel error={courses.error} retry={() => courses.refetch()} /></div> : null}

      {courses.data && courses.data.courses.length === 0 ? (
        <div className="mt-8">
          <EmptyState
            title={deferredQuery ? 'No courses match your search' : 'No courses imported yet'}
            action={
              !deferredQuery ? (
                <button className="btn-primary" onClick={() => importMutation.mutate()} disabled={importMutation.isPending}>
                  {importMutation.isPending ? 'Scanning library…' : 'Scan local Coursera library'}
                </button>
              ) : (
                <button className="btn-secondary" onClick={() => setQuery('')}>Clear search</button>
              )
            }
          >
            {deferredQuery
              ? 'Try a different word, or clear the search to see everything.'
              : 'The platform reads the archives you already downloaded. Nothing is downloaded again.'}
          </EmptyState>
        </div>
      ) : null}

      {lessonSearch.data && lessonSearch.data.lessons.length > 0 ? (
        <section className="mt-6">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Matching lessons</h2>
          <ul className="mt-2 divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white text-sm">
            {lessonSearch.data.lessons.map((lesson) => (
              <li key={lesson.lesson_id}>
                <Link
                  to={`/courses/${lesson.course_id}/learn/${lesson.lesson_id}`}
                  className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 hover:bg-slate-50"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-slate-800">{lesson.title}</span>
                    <span className="block truncate text-xs text-slate-500">
                      {lesson.course_title} · {lesson.module_title}
                    </span>
                  </span>
                  <span className="text-xs capitalize text-slate-400">{lesson.lesson_type}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <div className="mt-8 space-y-10">
        {groups.map((group) => (
          <section key={group.title}>
            {groups.length > 1 || group.title !== 'Individual courses' ? (
              <div className="mb-4 flex items-center gap-3">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">{group.title}</h2>
                <span className="text-xs text-slate-400">{group.courses.length} courses</span>
              </div>
            ) : null}
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {group.courses.map((course) => (
                <CourseCard key={course.id} course={course} />
              ))}
            </div>
          </section>
        ))}
      </div>

      {courses.data && courses.data.courses.some((course) => course.last_accessed) ? (
        <p className="mt-10 text-xs text-slate-400">
          Progress is stored locally in the platform database and never uploaded.
        </p>
      ) : null}
    </div>
  );
}
