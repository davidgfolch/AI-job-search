import { Page } from '@playwright/test';
import { test, expect } from './coverage.fixtures';
import { BASE_URL, setupPageLogging, setupSystemMocks, setupPaginatedJobsRoute } from './viewer.helpers';
import { PAGINATED_JOB_COUNT, PAGE_SIZE } from './viewer.mocks';

const jobRows = (page: Page) => page.locator('tr[id^="job-row-"]');

test.use({ bypassCSP: true });

test.describe('Viewer pagination with a list that fits on screen', () => {
    /* Tall viewport on purpose: a full page of rows must NOT fill the screen, which is the case that used
       to stall pagination because it could only be triggered by scrolling. */
    test.use({ viewport: { width: 1400, height: 2400 } });

    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
    });

    test('loads every page on its own, without any scrolling', async ({ page }) => {
        const { requestedPages } = await setupPaginatedJobsRoute(page);

        await page.goto(BASE_URL);

        await expect(jobRows(page)).toHaveCount(PAGINATED_JOB_COUNT);
        await expect(page.locator('.list-summary')).toContainText(`${PAGINATED_JOB_COUNT}/${PAGINATED_JOB_COUNT} loaded`);
        expect(requestedPages).toContain(2);
    });

    test('stops requesting pages once every job is loaded', async ({ page }) => {
        const { requestedPages } = await setupPaginatedJobsRoute(page);

        await page.goto(BASE_URL);
        await expect(page.locator('.list-summary')).toContainText(`${PAGINATED_JOB_COUNT}/${PAGINATED_JOB_COUNT} loaded`);
        await page.waitForTimeout(1500);

        // 25 jobs at the default size of 20 is exactly 2 pages: no third request may be issued.
        expect(new Set(requestedPages)).toEqual(new Set([1, 2]));
    });

    test('reaches the end of the list without a scrollbar, which is what broke the old scroll-only trigger', async ({ page }) => {
        await setupPaginatedJobsRoute(page);

        await page.goto(BASE_URL);
        await expect(jobRows(page)).toHaveCount(PAGINATED_JOB_COUNT);

        const measurement = await page.evaluate(() => {
            const container = document.querySelector('.job-table-container') as HTMLElement;
            return { scrollHeight: container.scrollHeight, clientHeight: container.clientHeight, scrollTop: container.scrollTop };
        });

        expect(measurement.scrollHeight).toBeLessThanOrEqual(measurement.clientHeight);
        expect(measurement.scrollTop).toBe(0);
    });
});

test.describe('Viewer pagination with a list taller than the screen', () => {
    test.use({ viewport: { width: 1400, height: 700 } });

    /* Pin the list to a fixed height before the app renders, so auto-load never sees page 1's end on
       screen in the unpinned layout and fetches page 2 before the list becomes its own scroll container.
       The element is attached as soon as `documentElement` exists (it is missing when an init script first
       runs, and a style appended then is dropped) and `!important` wins over the component stylesheet. */
    const pinListHeight = async (page: Page) => {
        await page.addInitScript(() => {
            const style = document.createElement('style');
            style.textContent = '.job-table-container { flex: none !important; height: 400px !important; }';
            const attach = () => {
                if (!style.isConnected && document.documentElement) document.documentElement.appendChild(style);
            };
            attach();
            new MutationObserver(() => attach()).observe(document, { childList: true, subtree: true });
        });
    };

    /** Guards the premise of these tests: the pin wins the cascade and the end of the list is past the
        trigger line, otherwise the prefetch margin would load the next page without any scrolling. */
    const expectEndOfListOutOfReach = async (page: Page) => {
        const measurement = await page.evaluate(() => ({
            containerHeight: Math.round((document.querySelector('.job-table-container') as HTMLElement).getBoundingClientRect().height),
            bottom: (document.querySelector('.job-table-sentinel') as HTMLElement).getBoundingClientRect().bottom
        }));
        expect(measurement.containerHeight, 'the pinned list height must win over the component stylesheet').toBe(400);
        expect(measurement.bottom, 'end of the list must be below the 200px trigger margin to be out of reach').toBeGreaterThan(700 + 200);
    };

    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
    });

    test('stops at the first page while the end of the list is below the fold', async ({ page }) => {
        const { requestedPages } = await setupPaginatedJobsRoute(page);

        await pinListHeight(page);
        await page.goto(BASE_URL);
        await expect(jobRows(page)).toHaveCount(PAGE_SIZE);
        await expectEndOfListOutOfReach(page);
        await expect(page.locator('.list-summary')).toContainText(`${PAGE_SIZE}/${PAGINATED_JOB_COUNT} loaded`);
        expect(requestedPages).toEqual([1]);
    });

    test('loads the next page when the list is scrolled to the bottom', async ({ page }) => {
        const { requestedPages } = await setupPaginatedJobsRoute(page);

        await pinListHeight(page);
        await page.goto(BASE_URL);
        await expect(jobRows(page)).toHaveCount(PAGE_SIZE);
        await expectEndOfListOutOfReach(page);

        await page.locator('.job-table-container').evaluate((el: HTMLElement) => { el.scrollTop = el.scrollHeight; });

        await expect(jobRows(page)).toHaveCount(PAGINATED_JOB_COUNT);
        await expect(page.locator('.list-summary')).toContainText(`${PAGINATED_JOB_COUNT}/${PAGINATED_JOB_COUNT} loaded`);
        expect(requestedPages).toEqual([1, 2]);
    });
});
