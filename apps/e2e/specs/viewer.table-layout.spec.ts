import { test, expect, Page } from './coverage.fixtures';
import { BASE_URL, setupPageLogging, setupSystemMocks, toggleFiltersIfNeeded } from './viewer.helpers';
import { setupBadgeJobsRoute } from './viewer.table-badges.helpers';

test.describe('Job table column layout', () => {
    test.use({ bypassCSP: true, viewport: { width: 1920, height: 1080 } });

    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupBadgeJobsRoute(page);
    });

    const measureColumns = (page: Page) => page.evaluate(() => {
        const table = document.querySelector('#job-table') as HTMLTableElement;
        const container = document.querySelector('.job-table-container') as HTMLElement;
        const widthOf = (columnClass: string) => Math.round((table.querySelector(`thead th.${columnClass}`) as HTMLElement).getBoundingClientRect().width);
        const styleOf = (columnClass: string) => getComputedStyle(table.querySelector(`thead th.${columnClass}`) as HTMLElement).display;
        return {
            tableLayout: getComputedStyle(table).tableLayout,
            checkbox: widthOf('checkbox-column'),
            title: widthOf('title-column'),
            salary: widthOf('salary-column'),
            company: widthOf('company-column'),
            location: widthOf('location-column'),
            modality: widthOf('modality-column'),
            created: widthOf('created-column'),
            status: widthOf('status-column'),
            statusWidth: Math.round(parseFloat(getComputedStyle(table).getPropertyValue('--status-col-width'))),
            displayed: ['title', 'salary', 'company', 'location', 'modality', 'created', 'status'].filter(name => styleOf(`${name}-column`) !== 'none').length,
            horizontalOverflow: container.scrollWidth - container.clientWidth,
            pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
        };
    });

    test('gives the spare width to the title, then salary, then company and location', async ({ page }) => {
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const columns = await measureColumns(page);

        expect(columns.tableLayout).toBe('fixed');
        expect(columns.title).toBeGreaterThan(columns.salary);
        expect(columns.salary).toBeGreaterThan(columns.company);
        expect(columns.company).toBeGreaterThan(columns.location);
        expect(columns.displayed).toBe(7);
        expect(columns.horizontalOverflow).toBeLessThanOrEqual(1);
        expect(columns.pageOverflow).toBeLessThanOrEqual(1);
    });

    test('keeps the checkbox, modality, created and status columns fixed instead of expanding', async ({ page }) => {
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const narrow = await measureColumns(page);
        await page.setViewportSize({ width: 2400, height: 1080 });
        await expect(page.locator('#job-row-1')).toBeVisible();
        const wide = await measureColumns(page);

        // Fixed columns keep their width; the extra panel width goes to the expanding ones.
        expect(narrow.checkbox).toBe(wide.checkbox);
        expect(narrow.modality).toBe(wide.modality);
        expect(narrow.created).toBe(wide.created);
        expect(narrow.status).toBe(wide.status);
        expect(wide.title - narrow.title).toBeGreaterThan(wide.salary - narrow.salary);

        // The status column is content-fit: 11 badges at 20px + 4px gaps + 16px cell padding, capped at 276px.
        expect(narrow.statusWidth).toBe(276);
        expect(narrow.status).toBe(narrow.statusWidth);
    });

    test('never wraps the status badges, so a busy row does not grow', async ({ page }) => {
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const badges = await page.locator('#job-row-1 .status-badge').evaluateAll(elements => elements.map(element => {
            const rect = element.getBoundingClientRect();
            return { width: Math.round(rect.width), height: Math.round(rect.height), top: Math.round(rect.top) };
        }));

        expect(badges).toHaveLength(11);
        expect(badges.every(badge => badge.width === 20 && badge.height === 20)).toBe(true);
        expect(new Set(badges.map(badge => badge.top)).size).toBe(1);
    });
});

test.describe('Job table on a small viewport', () => {
    test.use({ bypassCSP: true, viewport: { width: 900, height: 800 } });

    test.beforeEach(async ({ page }) => {
        setupPageLogging(page);
        await setupSystemMocks(page);
        await setupBadgeJobsRoute(page);
    });

    test('drops the columns that do not fit instead of overflowing the panel', async ({ page }) => {
        await page.goto(`${BASE_URL}?ids=1,2`);
        await expect(page.locator('#job-row-1')).toBeVisible();

        const fit = await page.evaluate(() => {
            const table = document.querySelector('#job-table') as HTMLTableElement;
            const container = document.querySelector('.job-table-container') as HTMLElement;
            const headers = Array.from(table.querySelectorAll('thead th')) as HTMLElement[];
            const visible = headers.filter(header => getComputedStyle(header).display !== 'none');
            return {
                containerWidth: container.clientWidth,
                visibleWidth: Math.round(visible.reduce((total, header) => total + header.getBoundingClientRect().width, 0)),
                horizontalOverflow: container.scrollWidth - container.clientWidth,
                pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                statusVisible: getComputedStyle(table.querySelector('thead th.status-column') as HTMLElement).display !== 'none',
                checkboxWidth: Math.round((table.querySelector('thead th.checkbox-column') as HTMLElement).getBoundingClientRect().width)
            };
        });

        expect(fit.horizontalOverflow).toBeLessThanOrEqual(1);
        expect(fit.pageOverflow).toBeLessThanOrEqual(1);
        expect(fit.visibleWidth).toBeLessThanOrEqual(fit.containerWidth + 1);
        expect(fit.statusVisible).toBe(true);
        expect(fit.checkboxWidth).toBeLessThanOrEqual(40);
    });

    test('collapses the filter pills to their icon and keeps the label as the tooltip', async ({ page }) => {
        await page.goto(BASE_URL);
        await expect(page.locator('#job-row-1')).toBeVisible();
        await toggleFiltersIfNeeded(page);

        const pill = page.locator('.filter-pill.has-icon').filter({ hasText: 'Flagged' }).first();
        await expect(pill).toBeVisible();

        const collapsed = await pill.evaluate(element => {
            const label = element.querySelector('.filter-pill-label') as HTMLElement;
            const icon = element.querySelector('.filter-pill-icon') as HTMLElement;
            return {
                labelWidth: Math.round(label.getBoundingClientRect().width),
                labelClip: getComputedStyle(label).clip,
                iconText: icon.textContent,
                iconVisible: icon.getBoundingClientRect().width > 0,
                title: element.getAttribute('title')
            };
        });

        expect(collapsed.labelWidth).toBeLessThanOrEqual(1);
        expect(collapsed.labelClip).toContain('rect');
        expect(collapsed.iconText).toBe('🚩');
        expect(collapsed.iconVisible).toBe(true);
        expect(collapsed.title).toBe('Flagged');
    });
});
