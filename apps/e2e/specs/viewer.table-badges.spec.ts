import { test, expect } from './coverage.fixtures';
import { BASE_URL, setupPageLogging, setupSystemMocks } from './viewer.helpers';
import { setupBadgeJobsRoute, statusBadgeColours, statusBadgeTexts } from './viewer.table-badges.helpers';

test.describe('Job table status badges', () => {
    test.use({ bypassCSP: true, viewport: { width: 1920, height: 1080 } });

    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupBadgeJobsRoute(page);
    });

    test('shows one icon per flag and a single badge for the interview pipeline', async ({ page }) => {
        // `?ids=` leaves the boolean filters unset, so no flag is filtered out of the status column.
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const texts = await statusBadgeTexts(page, 1);
        expect(texts).toEqual(['📝', '🚩', '❤️', '🚫', '👁️', '✅', '❌', '🔒', '2', '🤖', '⚡']);

        const interviewBadge = page.locator('#job-row-1 .status-badge.status-interview');
        await expect(interviewBadge).toHaveText('2');
        await expect(interviewBadge).toHaveAttribute('title', 'Interviews: Interview (RH), Interview (Tech)');
        await page.locator('#job-row-1 .status-badge.status-comments').hover();
        const commentsTooltip = page.getByRole('tooltip');
        await expect(commentsTooltip).toContainText('Called the recruiter');
        await expect(commentsTooltip).toContainText('Asked about the salary range');
        // `pre-wrap` is what turns the comment newlines into visible line breaks in every browser.
        await expect(commentsTooltip).toHaveCSS('white-space', 'pre-wrap');

        // Icons only: no letter fallback is rendered for a known flag.
        expect(texts.every(text => !/^[A-Za-z]$/.test(text))).toBe(true);

        expect(await statusBadgeTexts(page, 2)).toEqual([]);
    });

    test('paints negative flags red and keeps every other status neutral grey', async ({ page }) => {
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const [ignored] = await statusBadgeColours(page, 1, 'status-ignored');
        const [seen] = await statusBadgeColours(page, 1, 'status-seen');
        const [flagged] = await statusBadgeColours(page, 1, 'status-flagged');

        expect(ignored).not.toBe(seen);
        expect(flagged).toBe(ignored);

        // The negative tone is a translucent red: the red channel dominates.
        const channels = ignored.match(/[\d.]+/g)!.map(Number);
        expect(channels[0]).toBeGreaterThan(channels[1]);
        expect(channels[0]).toBeGreaterThan(channels[2]);
        expect(channels[3]).toBeLessThan(1);
    });

    test('omits the flags that the current filters already constrain', async ({ page }) => {
        // Default filters pin ignored/seen/applied/discarded/closed to `false` and ai_enriched to `true`.
        await page.goto(BASE_URL);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const texts = await statusBadgeTexts(page, 1);
        expect(texts).toEqual(['📝', '🚩', '❤️', '2', '⚡']);

        const filteredClasses = ['status-ignored', 'status-seen', 'status-applied', 'status-discarded', 'status-closed', 'status-ai_enriched'];
        for (const badgeClass of filteredClasses) {
            await expect(page.locator(`#job-row-1 .status-badge.${badgeClass}`)).toHaveCount(0);
        }
    });
});
