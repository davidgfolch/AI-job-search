import { test, expect } from './coverage.fixtures';
import { setupPageLogging, setupSystemMocks, setupDefaultJobsRoute } from './viewer.helpers';
import { MOCK_JOB_1, MOCK_JOB_2, MOCK_JOBS_LIST } from './viewer.mocks';
import { ViewerPage } from '../pages/ViewerPage';

test.use({ bypassCSP: true });

const JOB_1_PATCH_URL = (url: URL) => /\/api\/jobs\/1$/.test(url.pathname);
const JOB_1_PATCH = (req: { method(): string; url(): string }) => req.method() === 'PATCH' && JOB_1_PATCH_URL(new URL(req.url()));

test.describe('Viewer - flag invalid modality', () => {
    let viewer: ViewerPage;
    let patchBodies: Record<string, unknown>[];

    test.beforeEach(async ({ page }) => {
        patchBodies = [];
        viewer = new ViewerPage(page);
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupDefaultJobsRoute(page);
        await page.route(JOB_1_PATCH_URL, async (route) => {
            if (route.request().method() !== 'PATCH') return route.fallback();
            const body = route.request().postDataJSON() as Record<string, unknown>;
            patchBodies.push(body);
            await route.fulfill({ json: { ...MOCK_JOB_1, ...body } });
        });
        await viewer.open();
        await viewer.selectJob(1);
        await expect(viewer.detailModalityPills).toHaveCount(2);
    });

    test('requires confirmation and removes only the clicked modality', async ({ page }) => {
        await expect(viewer.detailModalityPill('REMOTE')).toHaveAttribute('title', 'click to remove & flag as invalid modality');
        await expect(viewer.detailModalityPill('HYBRID')).toHaveAttribute('title', 'click to remove & flag as invalid modality');

        await viewer.detailModalityPill('HYBRID').click();
        await expect(viewer.confirmDialog).toBeVisible();
        await viewer.cancelButton.click();
        await expect(viewer.confirmDialog).toBeHidden();
        expect(patchBodies).toHaveLength(0);

        const patchRequest = page.waitForRequest(JOB_1_PATCH);
        await viewer.detailModalityPill('HYBRID').click();
        await viewer.confirmButton.click();
        const body = (await patchRequest).postDataJSON();
        expect(body).toEqual({
            flagged: true,
            comments: 'aienrich: invalid modality (HYBRID)',
            modality: ['REMOTE'],
        });
        await expect(viewer.detailModalityPills).toHaveCount(1);
        await expect(viewer.detailModalityPill('REMOTE')).toBeVisible();
        await expect(page.locator('#job-modality-1 .modality-badge')).toHaveCount(1);
        await expect(page.locator('#job-row-1 .status-badge.status-flagged')).toBeVisible();
        await expect(page.locator('#job-row-1 .status-badge.status-comments')).toBeVisible();

        await page.locator('#tab-button-edit').click();
        await expect(page.locator('#job-1-comments')).toHaveValue('aienrich: invalid modality (HYBRID)');
        await expect(page.locator('#job-1-modality .modality-pill', { hasText: 'HYBRID' })).not.toHaveClass(/active/);
        await expect(page.locator('#job-1-modality .modality-pill', { hasText: 'REMOTE' })).toHaveClass(/active/);
    });

    test('prepends the note before existing comments', async ({ page }) => {
        const jobWithComments = { ...MOCK_JOB_1, comments: 'Existing note' };
        await page.route(/.*\/api\/jobs.*/, async (route) => {
            if (route.request().method() !== 'GET') return route.fallback();
            const url = route.request().url();
            if (/\/api\/jobs\/1$/.test(url)) return route.fulfill({ json: jobWithComments });
            if (/\/api\/jobs(\?|$)/.test(url)) return route.fulfill({ json: { ...MOCK_JOBS_LIST, items: [jobWithComments, MOCK_JOB_2] } });
            return route.fallback();
        });
        await page.reload();
        await viewer.selectJob(1);

        const patchRequest = page.waitForRequest(JOB_1_PATCH);
        await viewer.detailModalityPill('REMOTE').click();
        await viewer.confirmButton.click();
        expect((await patchRequest).postDataJSON()).toEqual({
            flagged: true,
            comments: 'aienrich: invalid modality (REMOTE)\nExisting note',
            modality: ['HYBRID'],
        });
    });
});
