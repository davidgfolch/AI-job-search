import { Page } from '@playwright/test';
import { MOCK_JOB_1, MOCK_JOB_2, MOCK_JOBS_LIST, MOCK_SEARCH_BACKEND, PAGINATED_JOBS, paginatedJobsResponse } from './viewer.mocks';
import { BASE_URL, setupPageLogging, setupTimezoneMock, setupModalityMock, setupSalaryHistoryMocks, setupAppBootstrapMocks } from './common.helpers';

export { BASE_URL, setupPageLogging, setupTimezoneMock, setupModalityMock, setupSalaryHistoryMocks };

export async function setupSystemMocks(page: Page) {
    await setupAppBootstrapMocks(page);
    await setupTimezoneMock(page);
    await setupModalityMock(page);
    await page.route(/.*\/api\/filter-configurations.*/, async (route) => {
        await route.fulfill({
            contentType: 'application/json',
            json: []
        });
    });
}

export async function setupDefaultJobsRoute(page: Page) {
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        console.log('MOCKING REQUEST:', url);
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            await route.fulfill({ json: MOCK_JOB_1 });
            return;
        }
        const searchParam = new URL(url).searchParams.get('search');
        if (searchParam === 'Backend') {
            console.log('REPLYING WITH BACKEND SEARCH RESULTS');
            await route.fulfill({ json: MOCK_SEARCH_BACKEND });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            console.log('REPLYING WITH DEFAULT JOB LIST');
            await route.fulfill({ json: MOCK_JOBS_LIST });
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        console.log('UNHANDLED REQUEST:', url);
        await route.fallback();
    });
}

export async function setupDuplicatedJobsRoute(page: Page) {
    const original = { ...MOCK_JOB_1, duplicated_id: 2 };
    const duplicated = { ...MOCK_JOB_2, title: 'Frontend Engineer (duplicated)', duplicated_id: null };
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            await route.fulfill({ json: url.endsWith('/2') ? duplicated : original });
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            await route.fulfill({ json: { items: [original, duplicated], total: 2, page: 1, size: 20 } });
            return;
        }
        await route.fallback();
    });
}

export async function setupPaginatedJobsRoute(page: Page) {
    const requestedPages: number[] = [];
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            const jobId = Number(url.split('/').pop());
            await route.fulfill({ json: PAGINATED_JOBS.find(job => job.id === jobId) ?? MOCK_JOB_1 });
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            const params = new URL(url).searchParams;
            const requestedPage = Number(params.get('page') || 1);
            requestedPages.push(requestedPage);
            await route.fulfill({ json: paginatedJobsResponse(requestedPage, Number(params.get('size') || 20)) });
            return;
        }
        console.log('UNHANDLED REQUEST:', url);
        await route.fallback();
    });
    return { requestedPages };
}

export async function setupStateChangeJobsRoute(page: Page) {
    let listRequestCount = 0;
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            const jobId = url.split('/').pop();
            if (jobId === '1') await route.fulfill({ json: MOCK_JOB_1 });
            if (jobId === '2') await route.fulfill({ json: MOCK_JOB_2 });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            listRequestCount++;
            if (listRequestCount === 1) {
                await route.fulfill({ json: MOCK_JOBS_LIST });
            } else {
                await route.fulfill({ 
                    json: { 
                        ...MOCK_JOBS_LIST, 
                        items: [MOCK_JOB_2], 
                        total: 1 
                    } 
                });
            }
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        await route.fallback();
    });
}

export async function setupBulkJobsRoute(page: Page) {
    let deleted = false;
    await page.route(/.*\/api\/jobs\/bulk.*/, async (route) => {
        if (route.request().url().includes('/bulk/delete')) {
            deleted = true;
            await route.fulfill({ json: { deleted: 2 } });
        } else {
            await route.fulfill({ json: { updated: 2 } });
        }
    });
    // The list is refetched after a bulk mutation, so the jobs route has to reflect the deletion; otherwise the
    // stale mock would put the deleted rows back in the list.
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        if (/\/api\/jobs\/bulk/.test(url)) {
            await route.fallback();
            return;
        }
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            await route.fulfill({ json: MOCK_JOB_1 });
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            await route.fulfill({ json: deleted ? { ...MOCK_JOBS_LIST, items: [], total: 0 } : MOCK_JOBS_LIST });
            return;
        }
        await route.fallback();
    });
}

export async function setupJobUpdateRoute(page: Page) {
    await page.route(/.*\/api\/jobs\/1/, async (route) => {
        if (route.request().method() === 'PATCH') {
            await route.fulfill({ json: { ...MOCK_JOB_1, applied: true } });
        } else {
            await route.fallback();
        }
    });
}

export async function toggleFiltersIfNeeded(page: Page) {
    const filterContent = page.locator('.filters-content');
    // Ensure the toggle button is fully hydrated and visible before clicking,
    // otherwise WebKit can miss the React state update that expands the panel.
    const toggle = page.locator('#toggle-filters');
    await toggle.waitFor({ state: 'visible', timeout: 10000 });
    // Use dispatchEvent to fire a real DOM click event; Playwright's click()
    // and page.evaluate().click() can fail to trigger React's synthetic
    // onClick on WebKit. Retry until the panel stays open: the configurations load
    // asynchronously and useFilterExpanded collapses the panel again when their count
    // arrives, which can happen right after a manual expansion.
    for (let attempt = 0; attempt < 10; attempt++) {
        if (await filterContent.count() === 0) {
            await toggle.dispatchEvent('click');
        }
        await page.waitForTimeout(200);
        if (await filterContent.count() > 0) break;
    }
    await filterContent.waitFor({ state: 'visible', timeout: 10000 });
    await page.locator('#filter-search').waitFor({ state: 'visible', timeout: 10000 });
}

export async function waitForFilterConfigurations(page: Page) {
    await page.waitForResponse(resp => resp.url().includes('api/filter-configurations') && resp.status() === 200);
}

export async function searchJobs(page: Page, searchTerm: string) {
    const responsePromise = page.waitForResponse(resp => 
        resp.url().includes(`search=${searchTerm}`) && resp.status() === 200
    );
    await page.locator('#filter-search').fill(searchTerm);
    await responsePromise;
}
