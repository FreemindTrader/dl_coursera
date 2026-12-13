import type { CourseSummary, DownloadJob, EnrolledCourse } from '../api';

export type CourseCardState =
  | 'available'
  | 'downloading'
  | 'preparing'
  | 'failed'
  | 'not-started'
  | 'in-progress'
  | 'completed';

export type CourseCard = {
  slug: string;
  title: string;
  description: string;
  photo_url: string | null;
  partner_name: string | null;
  state: CourseCardState;
  download_progress: number;
  learning_progress: number;
  local_course_id: number | null;
  last_lesson_id: number | null;
  job_id: number | null;
  job_status: string | null;
  job_message: string | null;
  enrolled: boolean;
};

const ACTIVE_STATUSES = new Set(['queued', 'running']);

function findJob(slug: string, jobs: DownloadJob[]): DownloadJob | null {
  return jobs.find((job) => job.slug === slug) ?? null;
}

function cardFromEnrolled(
  enrolled: EnrolledCourse,
  courses: CourseSummary[],
  jobs: DownloadJob[],
): CourseCard {
  const local = courses.find((course) => course.slug === enrolled.slug) ?? null;
  const job = findJob(enrolled.slug, jobs);
  const learning = local ? local.progress_percent : 0;

  let state: CourseCardState;
  if (local) {
    if (learning >= 100) state = 'completed';
    else if (local.completed_count > 0) state = 'in-progress';
    else state = 'not-started';
  } else if (job && ACTIVE_STATUSES.has(job.status)) {
    state = 'downloading';
  } else if (job && job.status === 'importing') {
    state = 'preparing';
  } else if (job && job.status === 'completed') {
    // Transfer finished but the course is not in the library yet: still indexing.
    state = 'preparing';
  } else if (job && (job.status === 'failed' || job.status === 'cancelled')) {
    state = 'failed';
  } else {
    state = 'available';
  }

  return {
    slug: enrolled.slug,
    title: enrolled.title,
    description: enrolled.description,
    // Only a downloaded course gets an image URL here (its local artwork).
    // Online-only cards fall back to the server-side poster cache in Thumb,
    // so Coursera's CDN is never hotlinked from the dashboard.
    photo_url: local ? local.artwork_url : null,
    partner_name: enrolled.partner_name,
    state,
    download_progress: job ? job.progress : 0,
    learning_progress: learning,
    local_course_id: local ? local.id : null,
    last_lesson_id: local ? local.last_lesson_id : null,
    job_id: job ? job.id : null,
    job_status: job ? job.status : null,
    job_message: job ? job.message : null,
    enrolled: true,
  };
}

function cardFromLocal(course: CourseSummary): CourseCard {
  return {
    slug: course.slug,
    title: course.title,
    description: course.description,
    photo_url: course.artwork_url,
    partner_name: course.collection_title || null,
    state: course.progress_percent >= 100
      ? 'completed'
      : course.completed_count > 0
        ? 'in-progress'
        : 'not-started',
    download_progress: 100,
    learning_progress: course.progress_percent,
    local_course_id: course.id,
    last_lesson_id: course.last_lesson_id,
    job_id: null,
    job_status: null,
    job_message: null,
    enrolled: false,
  };
}

export function buildCourseCards(
  enrolled: EnrolledCourse[],
  courses: CourseSummary[],
  jobs: DownloadJob[],
): { cards: CourseCard[]; localOnly: CourseCard[] } {
  const enrolledSlugs = new Set(enrolled.map((course) => course.slug));
  const cards = enrolled.map((course) => cardFromEnrolled(course, courses, jobs));
  const localOnly = courses
    .filter((course) => !enrolledSlugs.has(course.slug))
    .map(cardFromLocal);
  return { cards, localOnly };
}

export const stateLabels: Record<CourseCardState, string> = {
  available: 'Available to download',
  downloading: 'Downloading',
  preparing: 'Preparing course…',
  failed: 'Download failed',
  'not-started': 'Downloaded',
  'in-progress': 'Downloaded',
  completed: 'Completed',
};
