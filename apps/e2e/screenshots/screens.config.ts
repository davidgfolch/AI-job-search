import path from 'node:path';
import type { Page } from '@playwright/test';
import { setupDashboardMocks, setupJobsMocks, setupSkillsMocks, setupStatisticsMocks } from './mocks';
import { setupSettingsMocks } from '../specs/settings.helpers';
import { toggleFiltersIfNeeded } from '../specs/viewer.helpers';

/**
 * One entry per image published in the README gallery.
 *
 * - `name`     output file name: READMEs/assets/screenshots/<name>-<viewport>.png
 * - `path`     route of the app
 * - `waitFor`  CSS selector that must be visible before the capture
 * - `act`      optional interactions to reach the state you want to show
 * - `mock`     optional API mock (ignored when E2E_SCREENSHOTS_BASE_URL points at a live stack)
 * - `blur`     selectors blurred before the capture (on top of the global ones)
 * - `css`      extra CSS applied before the capture (e.g. unlock a `100vh` layout)
 * - `fullPage` capture the whole scrollable page (default: true)
 * - `fitToContent` grow the viewport until inner scroll panels show all their content (default: true)
 * - `maxHeight` cap for the grown viewport height (default: E2E_SCREENSHOTS_MAX_HEIGHT or 6000)
 * - `only`     restrict the capture to some viewports (project names)
 */
export type Shot = {
    name: string;
    path: string;
    waitFor?: string;
    act?: (page: Page) => Promise<void>;
    mock?: (page: Page) => Promise<void>;
    blur?: string[];
    css?: string;
    fullPage?: boolean;
    fitToContent?: boolean;
    maxHeight?: number;
    only?: string[];
};

/** Mocks are skipped when the generator targets a real stack (E2E_SCREENSHOTS_BASE_URL). */
export const USE_MOCKS = !process.env.E2E_SCREENSHOTS_BASE_URL;

export const SCREENSHOT_DIR = path.resolve(__dirname, '../../../READMEs/assets/screenshots');

/**
 * Blurred on every capture. `E2E_SCREENSHOTS_BLUR` adds ad-hoc selectors without editing this file,
 * e.g. `E2E_SCREENSHOTS_BLUR="#job-table tbody tr:nth-child(1) .company-column,.user-email" npm run screenshots`.
 * Any element marked with `data-sensitive` (or the `screenshot-blur` class) is always blurred.
 */
export const GLOBAL_BLUR_SELECTORS = (process.env.E2E_SCREENSHOTS_BLUR ?? '')
    .split(',')
    .map(selector => selector.trim())
    .filter(Boolean);

export const SHOTS: Shot[] = [
    {
        name: 'ui-viewer',
        path: '/',
        waitFor: '#job-table',
        mock: setupJobsMocks,
        act: async page => {
            /* On mobile the list and the detail panel are separate tabs; keep the list view. */
            if ((page.viewportSize()?.width ?? 0) > 700) {
                await page.locator('#job-row-1').click();
                await page.locator('#job-detail-title').waitFor({ state: 'visible' });
            }
        },
    },
    {
        name: 'ui-filters',
        path: '/',
        waitFor: '#toggle-filters',
        mock: setupJobsMocks,
        act: toggleFiltersIfNeeded,
        /* The mobile layout has no filter panel. */
        only: ['desktop', 'tablet'],
    },
    {
        name: 'ui-dashboard',
        path: '/dashboard',
        waitFor: '.infrastructure-grid',
        mock: setupDashboardMocks,
        /* Demo: host/IP addresses are the kind of detail a real capture may want to hide. */
        blur: ['.service-pill-address', '.ollama-status-address'],
    },
    {
        name: 'ui-statistics',
        path: '/statistics',
        waitFor: '.keyword-chart',
        mock: setupStatisticsMocks,
        /* The chart rows are sized from the viewport height in JS, so growing the viewport never fits
           them: pin the rows, unlock the 100vh shell and let `fullPage` take the whole grid. */
        css: 'html, body, #root, .app, .app-main, .statistics-page, .statistics-content { height: auto !important; overflow: visible !important; overflow-x: hidden !important; }\n.charts-grid { grid-auto-rows: 340px !important; }',
        fitToContent: false,
    },
    {
        name: 'ui-skills-manager',
        path: '/skills-manager',
        waitFor: '.skills-table',
        mock: setupSkillsMocks,
    },
    {
        name: 'ui-settings',
        path: '/settings',
        waitFor: '.env-groups-container',
        mock: setupSettingsMocks,
        blur: ['#env-COMMONLIB_OPENAI_API_KEY', '#env-COMMONLIB_OPENROUTER_API_KEY'],
    },
];
