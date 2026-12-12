import { test, type APIRequestContext, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

const output = join(process.cwd(), '..', '..', 'docs', 'screenshots');

async function capture(page: Page, name: string) {
  await page.screenshot({ path: join(output, `${name}.png`), fullPage: false });
}

async function firstLessonOfType(request: APIRequestContext, type: string): Promise<{ courseId: number; lessonId: number }> {
  const body = await (await request.get('/api/library/courses?q=IBM%20RAG%20and%20Agentic%20AI')).json();
  const course = body.courses[0];
  const detail = await (await request.get(`/api/library/courses/${course.id}`)).json();
  const lessons = detail.modules.flatMap((module: { lessons: { id: number; lesson_type: string; available: boolean }[] }) => module.lessons);
  const lesson = lessons.find((item: { lesson_type: string; available: boolean }) => item.lesson_type === type && item.available);
  return { courseId: course.id, lessonId: lesson.id };
}

test.describe('visual capture', () => {
  test.skip(!process.env.CAPTURE_SCREENSHOTS, 'set CAPTURE_SCREENSHOTS=1 to capture documentation screenshots');

  test('capture reference screenshots', async ({ page, request }) => {
    mkdirSync(output, { recursive: true });
    const video = await firstLessonOfType(request, 'video');
    const reading = await firstLessonOfType(request, 'reading');

    await page.goto('/');
    await page.waitForTimeout(500);
    await capture(page, 'library');

    await page.goto(`/courses/${video.courseId}`);
    await page.waitForTimeout(400);
    await capture(page, 'course-overview');

    await page.goto(`/courses/${video.courseId}/learn/${video.lessonId}`);
    await page.waitForTimeout(800);
    await capture(page, 'lesson-video');

    await page.goto(`/courses/${reading.courseId}/learn/${reading.lessonId}`);
    await page.waitForTimeout(1000);
    await capture(page, 'lesson-reading');

    await page.goto('/downloads');
    await page.waitForTimeout(300);
    await capture(page, 'downloads');

    await page.goto('/settings');
    await page.waitForTimeout(300);
    await capture(page, 'settings');

    await page.setViewportSize({ width: 1024, height: 768 });
    await page.goto(`/courses/${video.courseId}/learn/${video.lessonId}`);
    await page.waitForTimeout(600);
    await capture(page, 'lesson-video-tablet');
  });
});
