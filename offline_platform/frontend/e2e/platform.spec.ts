import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

type Lesson = {
  id: number;
  title: string;
  lesson_type: string;
  available: boolean;
  has_subtitles: boolean;
  resources: { id: number; kind: string; language: string }[];
};

type Course = {
  id: number;
  title: string;
  collection_title: string;
  lesson_count: number;
  modules: { id: number; lessons: Lesson[] }[];
};

async function certificateCourse(request: APIRequestContext): Promise<Course> {
  const response = await request.get('/api/library/courses?q=IBM%20RAG%20and%20Agentic%20AI');
  expect(response.ok()).toBeTruthy();
  const body = await response.json();
  const course = body.courses.find((item: Course) => item.collection_title === 'IBM RAG and Agentic AI');
  expect(course).toBeTruthy();
  const detail = await request.get(`/api/library/courses/${course.id}`);
  return (await detail.json()) as Course;
}

function lessonsOf(course: Course): Lesson[] {
  return course.modules.flatMap((module) => module.lessons);
}

async function gotoFirstLesson(page: Page, request: APIRequestContext, type: string, withSubtitles = false) {
  const course = await certificateCourse(request);
  const lesson = lessonsOf(course).find(
    (item) => item.lesson_type === type && item.available && (!withSubtitles || item.has_subtitles),
  );
  expect(lesson, `expected an available ${type} lesson`).toBeTruthy();
  await page.goto(`/courses/${course.id}/learn/${lesson!.id}`);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  return { course, lesson: lesson! };
}

test.describe('offline learning platform', () => {
  test('library lists the certificate and individual courses', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'My courses' })).toBeVisible();

    const empty = page.getByText('No courses imported yet');
    const certificateHeading = page.getByRole('heading', { name: 'IBM RAG and Agentic AI' });
    await expect(empty.or(certificateHeading).first()).toBeVisible({ timeout: 20_000 });
    if (await empty.isVisible().catch(() => false)) {
      await page.getByRole('button', { name: 'Scan local Coursera library' }).click();
      await expect(page.getByText(/Library scanned: [1-9]/)).toBeVisible({ timeout: 30_000 });
    }

    await expect(certificateHeading).toBeVisible({ timeout: 20_000 });
    await expect(page.getByRole('link', { name: 'Develop Generative AI Applications: Get Started' }).first()).toBeVisible();
    await expect(page.getByRole('link', { name: /Start learning|Continue learning/ }).first()).toBeVisible();
  });

  test('search finds a lesson by title', async ({ page }) => {
    await page.goto('/');
    await page.getByPlaceholder('Search courses and lessons').fill('Course Introduction');
    await expect(page.getByRole('heading', { name: 'Matching lessons' })).toBeVisible();
    await expect(page.getByRole('link', { name: /Course Introduction/ }).first()).toBeVisible();
  });

  test('course overview opens from the library', async ({ page, request }) => {
    const course = await certificateCourse(request);
    await page.goto(`/courses/${course.id}`);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(course.title);
    await expect(page.getByText('Course content')).toBeVisible();
    await expect(page.getByRole('link', { name: /Start learning|Resume learning/ })).toBeVisible();
  });

  test('video lesson plays local media with subtitles and persists completion', async ({ page, request }) => {
    const { course, lesson } = await gotoFirstLesson(page, request, 'video', true);

    const video = page.locator('video');
    await expect(video).toBeVisible();
    await expect(page.locator('video track[src*="/subtitles"]').first()).toHaveAttribute('src', /subtitles/);

    const mediaResponse = await page.request.get(`/api/library/resources/${lesson.resources.find((r) => r.kind === 'video')!.id}/file`, {
      headers: { Range: 'bytes=0-1023' },
    });
    expect(mediaResponse.status()).toBe(206);

    const mark = page.getByRole('button', { name: 'Mark as complete' });
    if (await mark.isVisible().catch(() => false)) {
      await mark.click();
    }
    await expect(page.getByRole('button', { name: 'Mark as incomplete' })).toBeVisible();
    await expect(page.getByText('Completed').first()).toBeVisible();

    await page.reload();
    await expect(page.getByRole('button', { name: 'Mark as incomplete' })).toBeVisible();

    const progress = await (await request.get(`/api/progress/courses/${course.id}`)).json();
    expect(progress.completed_count).toBeGreaterThan(0);
  });

  test('reading lesson renders sanitized content inside a sandboxed frame', async ({ page, request }) => {
    const { lesson } = await gotoFirstLesson(page, request, 'reading');
    const frame = page.frameLocator('iframe[title]');
    await expect(frame.locator('body')).toContainText(/\w{20,}/);
    await expect(page.locator('iframe')).toHaveAttribute('sandbox', '');
  });

  test('audio lesson or narration is playable', async ({ page, request }) => {
    const course = await certificateCourse(request);
    const audio = lessonsOf(course).find((lesson) => lesson.lesson_type === 'audio');
    if (!audio) {
      test.skip(true, 'No audio-only lesson exists in the imported certificate');
    }
    await page.goto(`/courses/${course.id}/learn/${audio!.id}`);
    await expect(page.locator('audio')).toBeVisible();
    await expect(page.getByRole('button', { name: /Hide transcript|Show transcript/ })).toBeVisible();
  });

  test('lesson navigation moves to the next lesson', async ({ page, request }) => {
    const { lesson } = await gotoFirstLesson(page, request, 'video');
    const next = page.getByRole('link', { name: /→$/ });
    if (await next.count()) {
      await next.click();
      await expect(page).toHaveURL(/\/learn\/\d+$/);
    }
  });

  test('download manager validates URLs without starting a download', async ({ page }) => {
    await page.goto('/downloads');
    await expect(page.getByRole('heading', { name: 'Downloads' })).toBeVisible();
    await page.getByLabel('Coursera URL').fill('https://example.com/learn/not-coursera');
    await page.getByRole('button', { name: 'Start download' }).click();
    await expect(page.getByText('Only coursera.org URLs are accepted')).toBeVisible();
  });

  test('settings page exposes local paths without cookie contents', async ({ page }) => {
    await page.goto('/settings');
    await expect(page.getByRole('heading', { name: 'Settings' })).toBeVisible();
    await expect(page.getByLabel('Library root', { exact: true })).toBeVisible();
    await expect(page.getByText(/Cookies file is (present|not present)/)).toBeVisible();
    await expect(page.getByText('secret')).toHaveCount(0);
  });
});

type GroupedLesson = Lesson & { group_title: string };
type GroupedCourse = {
  id: number;
  title: string;
  collection_title: string;
  modules: { title: string; lessons: GroupedLesson[] }[];
};

async function ibmWorkflowCourse(request: APIRequestContext): Promise<GroupedCourse | undefined> {
  const response = await request.get('/api/library/courses?q=IBM%20AI%20Enterprise%20Workflow');
  const body = await response.json();
  const course = body.courses.find(
    (item: GroupedCourse) => item.collection_title === 'IBM AI Enterprise Workflow',
  );
  if (!course) return undefined;
  const detail = await request.get(`/api/library/courses/${course.id}`);
  return (await detail.json()) as GroupedCourse;
}

test.describe('specialization outline parity', () => {
  test('course page keeps Coursera lesson groups and withheld items', async ({ page, request }) => {
    const course = await ibmWorkflowCourse(request);
    test.skip(!course, 'IBM AI Enterprise Workflow archive is not imported');
    const lessons = course!.modules.flatMap((module) => module.lessons);
    const groups = [...new Set(lessons.map((lesson) => lesson.group_title).filter(Boolean))];

    await page.goto(`/courses/${course!.id}`);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(course!.title);
    expect(groups.length).toBeGreaterThan(lessons.length / 10);
    for (const group of groups.slice(0, 3)) {
      await expect(page.getByText(group, { exact: true }).first()).toBeVisible();
    }
    await expect(page.getByText('Not downloaded').first()).toBeVisible();
  });

  test('withheld item explains the gap and offers no completion', async ({ page, request }) => {
    const course = await ibmWorkflowCourse(request);
    test.skip(!course, 'IBM AI Enterprise Workflow archive is not imported');
    const withheld = course!.modules
      .flatMap((module) => module.lessons)
      .find((lesson) => !lesson.available);
    expect(withheld).toBeTruthy();

    await page.goto(`/courses/${course!.id}/learn/${withheld!.id}`);
    await expect(page.getByText('No offline copy is available for this item.')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Mark as complete' })).toHaveCount(0);
  });
});
