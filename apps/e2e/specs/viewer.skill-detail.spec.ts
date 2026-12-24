import { test, expect } from './coverage.fixtures';
import { Page } from '@playwright/test';
import { BASE_URL, setupPageLogging, setupSystemMocks, setupDefaultJobsRoute } from './viewer.helpers';
import { MOCK_SKILLS_RESPONSE } from './skills.mocks';

test.use({
    bypassCSP: true,
});

const SKILL_MUTATION = (req: { method(): string; url(): string }) =>
    ['POST', 'PUT', 'DELETE'].includes(req.method()) && /\/api\/skills\/.+/.test(req.url());

async function setupSkillsRoute(page: Page) {
    await page.route(/.*\/api\/skills.*/, async (route) => {
        const req = route.request();
        if (req.method() === 'GET') {
            await route.fulfill({ contentType: 'application/json', json: MOCK_SKILLS_RESPONSE });
        } else {
            await route.fulfill({ status: 200, contentType: 'application/json', json: 'ok' });
        }
    });
}

test.describe('Viewer skill detail E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupDefaultJobsRoute(page);
        await setupSkillsRoute(page);
    });

    test('should render a visible eye icon on a learn-list skill pill', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await expect(page.locator('#job-detail-title')).toContainText('Frontend Engineer');
        const pill = page.locator('.skill-tag-learn').filter({ hasText: 'React' }).first();
        await expect(pill).toBeVisible();
        const icon = pill.getByLabel('Edit skill').locator('.skill-detail-icon');
        await expect(icon).toBeVisible();
        const iconColor = await icon.evaluate((el) => getComputedStyle(el).color);
        expect(iconColor).not.toBe('rgb(131, 185, 16)');
        expect(iconColor).toBe('rgb(255, 255, 255)');
    });

    test('should keep the skill in the learn list when the description tooltip is clicked', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await expect(page.locator('#job-detail-title')).toContainText('Frontend Engineer');

        const pill = page.locator('.skill-tag-learn').filter({ hasText: 'React' }).first();
        await pill.getByLabel('Edit skill').hover();
        const tooltip = page.getByRole('tooltip');
        await expect(tooltip).toBeVisible();
        await expect(tooltip).toContainText('A JavaScript library for building user interfaces');

        const mutations: string[] = [];
        page.on('request', (req) => {
            if (SKILL_MUTATION(req)) mutations.push(`${req.method()} ${req.url()}`);
        });

        await tooltip.click({ position: { x: 5, y: 5 } });
        await page.waitForTimeout(500);

        expect(mutations).toEqual([]);
        await expect(pill).toHaveClass(/skill-tag-learn/);
        await expect(page.locator('.skill-tag-learn').filter({ hasText: 'React' })).toHaveCount(1);
    });
});
