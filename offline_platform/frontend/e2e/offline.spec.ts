import { expect, test } from '@playwright/test';

type Course = {
  id: number;
  title: string;
  modules: { lessons: { id: number; lesson_type: string; available: boolean; has_subtitles: boolean }[] }[];
};

test('core learning works with every non-local request blocked', async ({ page, request }) => {
  const blocked: string[] = [];
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url());
    if (url.hostname === '127.0.0.1' || url.hostname === 'localhost') {
      await route.continue();
    } else {
      blocked.push(url.href);
      await route.abort();
    }
  });

  const body = await (await request.get('/api/library/courses?q=IBM%20RAG%20and%20Agentic%20AI')).json();
  const courseId: number = body.courses[0].id;
  const detail = (await (await request.get(`/api/library/courses/${courseId}`)).json()) as Course;
  const lessons = detail.modules.flatMap((module) => module.lessons);
  const video = lessons.find((lesson) => lesson.lesson_type === 'video' && lesson.available && lesson.has_subtitles)!;
  const reading = lessons.find((lesson) => lesson.lesson_type === 'reading' && lesson.available)!;

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'My courses' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'IBM RAG and Agentic AI' })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole('link', { name: detail.title }).first()).toBeVisible();

  await page.getByPlaceholder('Search courses and lessons').fill('Course Introduction');
  await expect(page.getByRole('link', { name: /Course Introduction/ }).first()).toBeVisible();

  await page.goto(`/courses/${courseId}/learn/${video.id}`);
  await expect(page.locator('video')).toBeVisible();
  const media = await page.evaluate(async (lessonId) => {
    const detail = await fetch(`/api/library/lessons/${lessonId}`).then((response) => response.json());
    const resource = detail.resources.find((item: { kind: string }) => item.kind === 'video');
    const response = await fetch(`/api/library/resources/${resource.id}/file`, {
      headers: { Range: 'bytes=0-2047' },
    });
    return { status: response.status, length: (await response.arrayBuffer()).byteLength };
  }, video.id);
  expect(media.status).toBe(206);
  expect(media.length).toBeGreaterThan(0);

  await page.goto(`/courses/${courseId}/learn/${reading.id}`);
  const frame = page.frameLocator('iframe[title]');
  await expect(frame.locator('body')).toContainText(/\w{20,}/);

  const progress = await page.evaluate(async (lessonId) => {
    const response = await fetch(`/api/progress/lessons/${lessonId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ position_seconds: 5 }),
    });
    return response.status;
  }, video.id);
  expect(progress).toBe(200);

  expect(blocked).toEqual([]);
});
