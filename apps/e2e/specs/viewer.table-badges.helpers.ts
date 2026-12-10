import { Page } from '@playwright/test';
import { MOCK_JOB_1 } from './viewer.mocks';

/* A row that carries every flag at once: the widest status column the list can produce. */
export const BUSY_JOB = {
    ...MOCK_JOB_1,
    id: 1,
    title: 'Full stack engineer with every status flag set',
    company: 'Badge Heavy Industries',
    location: 'Barcelona, Spain',
    flagged: true,
    like: true,
    ignored: true,
    seen: true,
    applied: true,
    discarded: true,
    closed: true,
    interview_rh: true,
    interview_tech: true,
    ai_enriched: true,
    easy_apply: true,
    comments: 'Called the recruiter\nAsked about the salary range',
};

export const PLAIN_JOB = { ...MOCK_JOB_1, id: 2, title: 'Plain engineer', company: 'Quiet Corp', ai_enriched: false };

export const BADGE_JOBS = { items: [BUSY_JOB, PLAIN_JOB], total: 2, page: 1, size: 20 };

export const setupBadgeJobsRoute = async (page: Page) => {
    await page.route(/.*\/api\/jobs.*/, async (route) => {
        const url = route.request().url();
        if (url.includes('/applied-by-company')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs\/\d+$/.test(url)) {
            await route.fulfill({ json: BUSY_JOB });
            return;
        }
        if (url.includes('/history')) {
            await route.fulfill({ json: [] });
            return;
        }
        if (/\/api\/jobs(\?|$)/.test(url)) {
            await route.fulfill({ json: BADGE_JOBS });
            return;
        }
        await route.fallback();
    });
};

export const statusBadgeTexts = (page: Page, jobId: number) =>
    page.locator(`#job-row-${jobId} .status-badge`).allTextContents();

export const statusBadgeColours = (page: Page, jobId: number, badgeClass: string) =>
    page.locator(`#job-row-${jobId} .status-badge.${badgeClass}`).evaluateAll(
        badges => badges.map(badge => getComputedStyle(badge).backgroundColor)
    );
