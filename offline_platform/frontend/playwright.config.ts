import { defineConfig } from '@playwright/test';

const python = process.env.OFFLINE_PLATFORM_PYTHON || 'python';

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:8000',
    channel: 'msedge',
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
    cwd: '../backend',
    url: 'http://127.0.0.1:8000/api/health',
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
