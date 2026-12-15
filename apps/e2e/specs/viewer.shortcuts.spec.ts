import { test, expect, type Page } from './coverage.fixtures';
import {
    BASE_URL,
    setupPageLogging,
    setupSystemMocks,
    setupDefaultJobsRoute,
} from './viewer.helpers';
import { setupConfigurationsMocks } from './configurations.helpers';

test.use({
    bypassCSP: true,
});

const PATCH_JOB = (req: { method(): string; url(): string }) => req.method() === 'PATCH' && /\/api\/jobs\/\d+$/.test(req.url());

const openShortcutsPopup = async (page: Page) => {
    await page.getByRole('button', { name: 'Menu', exact: true }).click();
    await page.getByRole('button', { name: 'Shortcuts', exact: true }).click();
};

test.describe('Viewer Keyboard Shortcuts E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupDefaultJobsRoute(page);
    });

    test('should ignore the selected job with Alt+i', async ({ page }) => {
        const patchRequest = page.waitForRequest(PATCH_JOB);
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+i');
        expect((await patchRequest).postDataJSON()).toEqual({ ignored: true });
    });

    test('should open the apply modal with Alt+a', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+a');
        await expect(page.locator('.modal-content')).toBeVisible();
        await expect(page.getByText('Mark as Applied')).toBeVisible();
    });

    test('should select the next job with Alt+n', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await expect(page.locator('#job-detail-title')).toContainText('Frontend Engineer');
        await page.keyboard.press('Alt+n');
        await expect(page.locator('#job-detail-title')).toContainText('Backend Developer');
    });

    test('should select the previous job with Alt+p', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-2').click();
        await expect(page.locator('#job-detail-title')).toContainText('Backend Developer');
        await page.keyboard.press('Alt+p');
        await expect(page.locator('#job-detail-title')).toContainText('Frontend Engineer');
    });

    test('should open the selected job url with Alt+o', async ({ page }) => {
        await page.context().route('http://example.com/**', async (route) => {
            await route.fulfill({ status: 200, contentType: 'text/html', body: '<html><body></body></html>' });
        });
        const popupPromise = page.waitForEvent('popup');
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+o');
        const popup = await popupPromise;
        await popup.waitForURL('http://example.com/1');
        expect(popup.url()).toBe('http://example.com/1');
        await popup.close();
    });

    test('should focus the jobs list with Alt+l', async ({ page }) => {
        await page.goto(BASE_URL);
        await expect(page.locator('#job-row-1')).toBeVisible();
        await page.keyboard.press('Alt+l');
        const activeClass = await page.evaluate(() => document.activeElement?.className || '');
        expect(activeClass).toContain('job-table-container');
    });

    test('should open the edit view with Alt+e', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+e');
        await expect(page.locator('#tab-button-edit')).toHaveClass(/active/);
        await expect(page.locator('.job-edit-form:has(.toggle-edit-btn)')).toBeVisible();
    });

    test('should return to the list view and focus it with Alt+l from another view', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+e');
        await expect(page.locator('#tab-button-edit')).toHaveClass(/active/);
        await page.keyboard.press('Alt+l');
        await expect(page.locator('#tab-button-list')).toHaveClass(/active/);
        await expect.poll(() => page.evaluate(() => document.activeElement?.className || '')).toContain('job-table-container');
    });

    test('should focus the job detail with Alt+j', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await page.keyboard.press('Alt+j');
        const activeClass = await page.evaluate(() => document.activeElement?.className || '');
        expect(activeClass).toContain('job-detail-content');
    });

    test('should disable shortcuts when toggled off', async ({ page }) => {
        let patched = false;
        page.on('request', req => {
            if (PATCH_JOB(req)) patched = true;
        });
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await openShortcutsPopup(page);
        await page.getByTitle('Keyboard shortcuts enabled').click();
        await page.keyboard.press('Escape');
        await page.keyboard.press('Alt+i');
        await page.waitForTimeout(500);
        expect(patched).toBe(false);
    });
});

test.describe('Viewer Shortcut Hints E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupDefaultJobsRoute(page);
    });

    test('should show shortcut hints on the job list toolbar while Alt is held', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await expect(page.locator('#job-detail-title')).toBeVisible();

        const toolbarBadges = page.locator('.list-header-actions .shortcut-badge');
        await expect(toolbarBadges).toHaveCount(0);
        await page.keyboard.down('Alt');
        await expect(toolbarBadges.filter({ hasText: 'Alt+I' })).toBeVisible();
        await expect(toolbarBadges.filter({ hasText: 'Alt+A' })).toBeVisible();
        await expect(toolbarBadges.filter({ hasText: 'Alt+N' })).toBeVisible();
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+L' }).first()).toBeVisible();
        await expect(page.locator('#tab-button-edit .shortcut-badge')).toHaveText('Alt+E');
        await page.keyboard.up('Alt');
        await expect(page.locator('.shortcut-badge')).toHaveCount(0);
    });

    test('should show shortcut hints on the job detail while Alt is held', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();
        await expect(page.locator('#job-detail-title')).toContainText('Frontend Engineer');

        await expect(page.locator('.shortcut-badge')).toHaveCount(0);
        await page.keyboard.down('Alt');
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+O' })).toBeVisible();
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+J' })).toBeVisible();
        await page.keyboard.up('Alt');
        await expect(page.locator('.shortcut-badge')).toHaveCount(0);
    });

    test('should keep shortcut hints visible when the window regains focus with Alt held', async ({ page }) => {
        await page.goto(BASE_URL);
        await page.locator('#job-row-1').click();

        await page.keyboard.down('Alt');
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+I' })).toBeVisible();
        await page.evaluate(() => window.dispatchEvent(new Event('focus')));
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+I' })).toBeVisible();
        await page.mouse.move(300, 300);
        await expect(page.locator('.shortcut-badge').filter({ hasText: 'Alt+I' })).toBeVisible();
        await page.keyboard.up('Alt');
        await expect(page.locator('.shortcut-badge')).toHaveCount(0);
    });
});

test.describe('Viewer Pinned Filter Keyboard Shortcuts E2E', () => {
    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupConfigurationsMocks(page);
    });

    test('should load the pinned filter configuration with Alt+1 by position', async ({ page }) => {
        await page.goto(BASE_URL);
        await expect(page.locator('#job-row-1')).toBeVisible();
        await expect(page.locator('.pinned-config-item').first()).toBeVisible();
        await page.waitForTimeout(100);
        await page.keyboard.press('Alt+1');
        await expect(page.locator('#job-row-1')).not.toBeVisible();
        await expect(page.locator('#job-row-2')).toBeVisible();
    });

    test('should list pinned filters in the shortcuts help modal', async ({ page }) => {
        await page.goto(BASE_URL);
        await openShortcutsPopup(page);
        await expect(page.getByText('Load pinned filters:')).toBeVisible();
        await expect(page.locator('.shortcuts-table')).toContainText('Backend Filter');
        await expect(page.locator('.shortcuts-table')).toContainText('Alt+1');
    });
});
