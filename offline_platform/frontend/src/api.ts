export type Health = {
  status: 'ok' | 'degraded';
  version: string;
  database: boolean;
  library_root: string;
  library_root_exists: boolean;
  courses: number;
  lessons: number;
};

export type Progress = {
  completed: boolean;
  position_seconds: number;
  updated_at: string | null;
};

export type Resource = {
  id: number;
  kind: string;
  name: string;
  language: string;
  mime: string;
  available: boolean;
};

export type Lesson = {
  id: number;
  module_id: number;
  title: string;
  group_title: string;
  lesson_type: string;
  position: number;
  duration: number | null;
  available: boolean;
  has_subtitles: boolean;
  progress: Progress;
  resources: Resource[];
};

export type Module = {
  id: number;
  title: string;
  description: string;
  position: number;
  lessons: Lesson[];
};

export type CourseSummary = {
  id: number;
  slug: string;
  title: string;
  description: string;
  kind: string;
  collection_slug: string;
  collection_title: string;
  artwork_url: string | null;
  source_url: string;
  module_count: number;
  lesson_count: number;
  group_count: number;
  completed_count: number;
  progress_percent: number;
  last_lesson_id: number | null;
  last_accessed: string | null;
};

export type CourseDetail = CourseSummary & { modules: Module[] };

export type SearchResult = {
  query: string;
  courses: CourseSummary[];
  lessons: {
    lesson_id: number;
    course_id: number;
    course_title: string;
    module_title: string;
    title: string;
    lesson_type: string;
  }[];
};

export type ImportResult = {
  courses: number;
  modules: number;
  lessons: number;
  resources: number;
  skipped: string[];
  errors: string[];
};

export type Settings = {
  library_root: string;
  media_root: string;
  cookies_path: string;
  cookies_exists: boolean;
  download_dir: string;
  downloader_python: string;
  subtitle_languages: string;
  download_quizzes: string;
  download_reading_audio: string;
  playback_speed: string;
};

export type DownloadJob = {
  id: number;
  slug: string;
  url: string;
  spec: boolean;
  destination: string;
  status: string;
  progress: number;
  message: string;
  error: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  recent_log?: string[];
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail.map((item: { msg?: string }) => item.msg ?? 'Invalid input').join('; ');
    }
    return JSON.stringify(body);
  } catch {
    return response.statusText || 'Request failed';
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(path, { headers: { Accept: 'application/json' } });
  if (!response.ok) throw new ApiError(response.status, await parseError(response));
  return (await response.json()) as T;
}

export async function apiText(path: string): Promise<string> {
  const response = await fetch(path, { headers: { Accept: 'text/plain' } });
  if (!response.ok) throw new ApiError(response.status, await parseError(response));
  return response.text();
}

export async function apiSend<T>(path: string, method: 'POST' | 'PUT' | 'DELETE', body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new ApiError(response.status, await parseError(response));
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function fetchCourses(query = ''): Promise<{ courses: CourseSummary[]; total: number }> {
  const suffix = query.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';
  return apiGet(`/api/library/courses${suffix}`);
}

export function fetchCourse(courseId: number | string): Promise<CourseDetail> {
  return apiGet(`/api/library/courses/${courseId}`);
}

export function fetchLesson(lessonId: number): Promise<Lesson> {
  return apiGet(`/api/library/lessons/${lessonId}`);
}

export function rescanLibrary(): Promise<ImportResult> {
  return apiSend('/api/library/rescan', 'POST');
}

export function saveLessonProgress(
  lessonId: number,
  body: { completed?: boolean; position_seconds?: number },
): Promise<Progress> {
  return apiSend(`/api/progress/lessons/${lessonId}`, 'PUT', body);
}

export function fetchSettings(): Promise<Settings> {
  return apiGet('/api/settings');
}

export function saveSettings(body: Partial<Settings>): Promise<Settings> {
  return apiSend('/api/settings', 'PUT', body);
}

export function fetchDownloads(): Promise<DownloadJob[]> {
  return apiGet('/api/downloads');
}

export function fetchDownload(id: number): Promise<DownloadJob> {
  return apiGet(`/api/downloads/${id}`);
}

export function createDownload(body: {
  url: string;
  destination?: string;
  options: { quizzes: boolean; reading_audio: boolean; subtitles: string };
}): Promise<DownloadJob> {
  return apiSend('/api/downloads', 'POST', body);
}

export function cancelDownload(id: number): Promise<DownloadJob> {
  return apiSend(`/api/downloads/${id}/cancel`, 'POST');
}

export function retryDownload(id: number): Promise<DownloadJob> {
  return apiSend(`/api/downloads/${id}/retry`, 'POST');
}

export type CourseraSession = {
  cookies_path: string;
  cookies_exists: boolean;
  authenticated: boolean;
  user_id: string | null;
  error: string | null;
};

export type EnrolledCourse = {
  id: string;
  slug: string;
  title: string;
  description: string;
  photo_url: string | null;
  partner_name: string | null;
  in_library: boolean;
};

export type EnrolledProgram = {
  slug: string;
  title: string;
  description: string;
  photo_url: string | null;
  partner_name: string | null;
  course_count: number;
  in_library_courses: number;
  courses: EnrolledCourse[];
};

export type EnrolledCourses = {
  authenticated: boolean;
  error: string | null;
  courses: EnrolledCourse[];
  programs?: EnrolledProgram[];
};

export type CourseraCourse = {
  id: string;
  slug: string;
  title: string;
  description: string;
  photo_url: string | null;
  partner_name: string | null;
};

export type Inspection = {
  type: 'course' | 'specialization' | 'unknown';
  slug: string;
  title: string | null;
  description: string | null;
  photo_url: string | null;
  partner_name: string | null;
  courses: CourseraCourse[];
};

export function fetchCourseraSession(): Promise<CourseraSession> {
  return apiGet('/api/coursera/session');
}

export function importCourseraCookies(content: string): Promise<CourseraSession> {
  return apiSend('/api/coursera/cookies', 'POST', { content });
}

export function fetchEnrolledCourses(q = '', refresh = false): Promise<EnrolledCourses> {
  const params = new URLSearchParams();
  if (q.trim()) params.set('q', q.trim());
  if (refresh) params.set('refresh', '1');
  const suffix = params.toString() ? `?${params.toString()}` : '';
  return apiGet(`/api/coursera/enrolled${suffix}`);
}

export function inspectSlug(slug: string): Promise<Inspection> {
  return apiSend('/api/coursera/inspect', 'POST', { slug });
}

export type AuthStatus = {
  cookies_path: string;
  cookies_exists: boolean;
  authenticated: boolean;
  user_id: string | null;
  error: string | null;
  login_in_progress: boolean;
  phase: 'idle' | 'opening' | 'waiting' | 'verifying' | 'success' | 'failed' | 'cancelled';
  login_error: string | null;
  validated_at: string | null;
  expires_at: number | null;
};

export function fetchAuthStatus(validate = true): Promise<AuthStatus> {
  return apiGet(`/api/auth/status?validate=${validate ? '1' : '0'}`);
}

export function startLogin(): Promise<AuthStatus> {
  return apiSend('/api/auth/login', 'POST');
}

export function cancelLogin(): Promise<AuthStatus> {
  return apiSend('/api/auth/cancel', 'POST');
}

export function logoutCoursera(): Promise<AuthStatus> {
  return apiSend('/api/auth/logout', 'POST');
}

export function validateAuth(): Promise<AuthStatus> {
  return apiGet('/api/auth/validate');
}

export type Program = {
  collection_slug: string;
  title: string;
  course_count: number;
  artwork_url: string | null;
  lesson_count: number;
  completed_count: number;
  progress_percent: number;
  last_accessed: string | null;
  courses: CourseSummary[];
};

export function fetchPrograms(): Promise<{ programs: Program[]; total: number }> {
  return apiGet('/api/library/programs');
}
