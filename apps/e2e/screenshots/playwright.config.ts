import { defineConfig } from '@playwright/test';
import path from 'node:path';

/**
 * Screenshot generator for the README gallery.
 *
 * Two targets:
 * - default: the Vite dev server with every `/api/**` call mocked (deterministic, no backend/DB, safe in CI)
 * - `E2E_SCREENSHOTS_BASE_URL=http://localhost:5173`: a running stack (e.g. `docker-compose up -d`), no mocks
 *
 * Run with `npm run screenshots` from apps/e2e. Output: READMEs/assets/screenshots/<shot>-<project>.png
 */
const LIVE_BASE_URL = process.env.E2E_SCREENSHOTS_BASE_URL;
const BASE_URL = LIVE_BASE_URL ?? 'http://127.0.0.1:5174';

export default defineConfig({
  testDir: '.',
  testMatch: '**/*.shot.ts',
  outputDir: path.resolve(__dirname, 'test-results'),
  fullyParallel: true,
  reporter: 'list',
  timeout: 60_000,
  expect: { timeout: 30_000 },
  use: {
    baseURL: BASE_URL,
    /* Freeze animations/caret so repeated runs produce the same pixels. */
    animations: 'disabled',
    caret: 'hide',
  },
  /* One project per CSS viewport. Add a project to capture an extra size. */
  projects: [
    { name: 'desktop', use: { viewport: { width: 1640, height: 900 } } },
    { name: 'tablet', use: { viewport: { width: 1024, height: 768 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  /* Same isolated dev server the e2e suite uses: mocked API, no backend wait, port 5174. */
  webServer: LIVE_BASE_URL
    ? undefined
    : {
        command: 'npm run dev --prefix ../../web -- --port 5174 --strictPort',
        url: 'http://127.0.0.1:5174',
        reuseExistingServer: false,
        env: { WEB_BACKEND_WAIT_TIMEOUT_SECONDS: '0', COMMONLIB_BACKEND_DISCOVERY: 'False', COMMONLIB_BACKEND_URL: 'http://127.0.0.1:1' },
      },
});
