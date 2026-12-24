import { Page } from '@playwright/test';
import { MOCK_JOB_1 } from './viewer.mocks';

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
