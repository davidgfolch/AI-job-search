import { test, expect } from './coverage.fixtures';
import { Page } from '@playwright/test';
import { BASE_URL, setupPageLogging, setupAppBootstrapMocks } from './common.helpers';

const KEYWORD_STATS = {
    items: [
        { date: '2026-11-19', site: 'Linkedin', keyword: 'python', reported_total: 40, processed: 20, new: 18, duplicates: 2, duplicate_ids: '91,92' },
        { date: '2026-11-19', site: 'Linkedin', keyword: 'java', reported_total: 10, processed: 5, new: 5, duplicates: 0, duplicate_ids: '' },
        { date: '2026-11-19', site: 'Indeed', keyword: 'python', reported_total: 5, processed: 5, new: 1, duplicates: 4, duplicate_ids: '7,8,9,10' },
        { date: '2026-11-19', site: 'Glassdoor', keyword: 'python', reported_total: 99, processed: 99, new: 50, duplicates: 49, duplicate_ids: '77' },
    ],
    truncated: false,
};

const FILTER_CONFIG_STATS = [
    { name: 'JVM Spring', count: 987 },
    { name: 'Python Backend', count: 1224 },
];

const SKILL_DEMAND_STATS = {
    items: [
        { name: 'Python', count: 20, category: 'Backend' },
        { name: 'React', count: 10, category: 'Frontend' },
        { name: 'SQL', count: 5, category: 'Data' },
    ],
    categories: ['All', 'Backend', 'Data', 'Frontend'],
};

async function setupStatisticsMocks(page: Page) {
    await setupAppBootstrapMocks(page);
    await page.route(/.*\/api\/statistics\/.*/, async route => {
        const url = route.request().url();
        const payload = url.includes('/keywords') ? KEYWORD_STATS
            : url.includes('/filter-configs') ? FILTER_CONFIG_STATS
            : url.includes('/skills') ? SKILL_DEMAND_STATS : [];
        await route.fulfill({ contentType: 'application/json', json: payload });
    });
}

test.describe('Statistics E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupStatisticsMocks(page);
    });

    test('shows keyword lines for the default site and filters by site', async ({ page }) => {
        await page.goto(`${BASE_URL}/statistics`);
        await expect(page.getByText('Keyword totals & duplicates by date')).toBeVisible();
        await expect(page.locator('.keyword-chart .recharts-line')).toHaveCount(2);
        await expect(page.locator('.keyword-chart .recharts-bar')).toHaveCount(0);
        await expect(page.getByLabel('Site')).toHaveValue('Linkedin');
        await expect(page.getByText('python', { exact: true }).first()).toBeVisible();
        await expect(page.getByText('Already-in-DB duplicates by keyword')).toHaveCount(0);

        await page.getByLabel('Site').selectOption('(All)');
        await expect(page.getByText('python', { exact: true }).first()).toBeVisible();
        await expect(page.locator('.keyword-chart .recharts-line')).toHaveCount(2);
    });

    test('shows one bar per filter configuration and its name in the tooltip', async ({ page }) => {
        const requested: string[] = [];
        await page.route(/.*\/api\/statistics\/filter-configs.*/, async route => {
            requested.push(route.request().url());
            await route.fallback();
        });
        await page.goto(`${BASE_URL}/statistics`);
        const section = page.locator('.chart-section', { has: page.getByRole('heading', { name: 'Filter Configurations & Job Counts' }) });
        await expect(section.locator('.recharts-rectangle')).toHaveCount(2);

        await section.locator('.recharts-rectangle').first().hover();
        const tooltip = section.locator('.recharts-tooltip-wrapper');
        await expect(tooltip.getByText('JVM Spring')).toBeVisible();
        await expect(tooltip.getByText('Job Count: 987')).toBeVisible();

        // The counts come from the backend query scoped to the chart date range.
        expect(requested[0]).toContain('start_date=');
        expect(requested[0]).toContain('end_date=');
    });

    test('shows demanding skills sorted by count with scope, category and top-N controls', async ({ page }) => {
        const requested: string[] = [];
        await page.route(/.*\/api\/statistics\/skills.*/, async route => {
            requested.push(route.request().url());
            await route.fallback();
        });
        await page.goto(`${BASE_URL}/statistics`);
        const section = page.locator('.chart-section', { has: page.getByRole('heading', { name: 'Demanding skills' }) });
        await section.getByTitle('Expand to Full Screen').click();
        await expect(section.locator('.recharts-bar .recharts-rectangle')).toHaveCount(3);
        const heights = await section.locator('.recharts-bar .recharts-rectangle').evaluateAll(bars => bars.map(bar => Number(bar.getAttribute('height'))));
        expect(heights).toEqual([...heights].sort((a, b) => b - a));

        await expect(section.getByLabel('Skill type')).toHaveValue('required');
        await expect(section.getByLabel('Skill category')).toHaveValue('All');
        await expect(section.getByLabel('Top N skills')).toHaveValue('50');
        await section.getByLabel('Skill type').selectOption('optional');
        await expect.poll(() => requested.some(url => url.includes('mode=optional'))).toBe(true);
        await section.getByLabel('Skill category').selectOption('Backend');
        await expect.poll(() => requested.some(url => url.includes('category=Backend'))).toBe(true);
        await section.getByLabel('Top N skills').fill('2');
        await expect.poll(() => requested.some(url => url.includes('limit=2'))).toBe(true);
    });
});
