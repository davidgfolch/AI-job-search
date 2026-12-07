import { defineConfig, devices } from '@playwright/test';

/**
 * See https://playwright.dev/docs/test-configuration.
 */
const projects = [
  {
    name: 'chromium',
    use: {
      ...devices['Desktop Chrome'],
      /* --disable-web-security is a Chromium-only flag; WebKit/Firefox reject it. */
      launchOptions: { args: ['--disable-web-security'] },
    },
  },

  {
    name: 'firefox',
    use: { ...devices['Desktop Firefox'] },
  },

  {
    name: 'webkit',
    use: { ...devices['Desktop Safari'] },
  },
];

export default defineConfig({
  testDir: './specs',
  /* Run tests in files in parallel */
  fullyParallel: true,
  /* Fail the build on CI if you accidentally left test.only in the source code. */
  forbidOnly: !!process.env.CI,
  /* Retry on CI only */
  retries: process.env.CI ? 2 : 0,
  /* Opt out of parallel tests on CI. */
  workers: process.env.CI ? 1 : undefined,
  /* Merge Chromium V8 coverage (collected per-test in coverage.fixtures.ts). */
  globalSetup: './coverage.setup.ts',
  globalTeardown: './coverage.teardown.ts',
  /* Reporter to use. See https://playwright.dev/docs/test-reporters */
  reporter: [['html', { open: 'never' }]],
  /* Vite dev server compiles modules on-demand; cold starts need a longer expect timeout. */
  expect: {
    timeout: 30_000,
  },
  /* Shared settings for all the projects below. See https://playwright.dev/docs/api/class-testoptions. */
  use: {
    /* Base URL to use in actions like `await page.goto('')`. */
    // baseURL: 'http://localhost:3000',

    /* Collect trace when retrying the failed test. See https://playwright.dev/docs/trace-viewer */
    trace: 'on-first-retry',
  },

  /* Configure projects for major browsers.
     Locally only chromium runs: Playwright applies `workers` per project, so three
     browsers fan out to 3x half the CPU cores and starve parallel dev sessions. CI
     keeps the full matrix; set E2E_ALL_BROWSERS=1 to run all three locally too. */
  projects: process.env.CI || process.env.E2E_ALL_BROWSERS ? projects : projects.slice(0, 1),

  /* Run your local dev server before starting the tests.
     Use a dedicated port (not 5173) so the Docker web container (also on 5173)
     is never reused: its Vite runs on a slow WSL bind-mount and drops clicks.
     The e2e specs mock the API, so the dev server must not wait for a backend:
     WEB_BACKEND_WAIT_TIMEOUT_SECONDS=0 serves immediately and COMMONLIB_BACKEND_DISCOVERY=False
     skips the LAN scan that would otherwise delay the boot by ~30s.
     COMMONLIB_BACKEND_URL pins the proxy to an unreachable port: backendUrlCandidates()
     returns only the configured URL, so an unmocked request can never reach the
     live backend (and its database) even if a route mock leaks. The server is
     never reused, because a reused one could point at the live backend. */
  webServer: {
    command: 'npm run dev --prefix ../web -- --port 5174 --strictPort',
    url: 'http://127.0.0.1:5174',
    reuseExistingServer: false,
    env: { WEB_BACKEND_WAIT_TIMEOUT_SECONDS: '0', COMMONLIB_BACKEND_DISCOVERY: 'False', COMMONLIB_BACKEND_URL: 'http://127.0.0.1:1' },
  },
});
