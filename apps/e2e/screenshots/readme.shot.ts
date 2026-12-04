import path from 'node:path';
import { test, type Page } from '@playwright/test';
import { GLOBAL_BLUR_SELECTORS, SCREENSHOT_DIR, SHOTS, USE_MOCKS } from './screens.config';
import { installBaseMocks } from './mocks';

const ALWAYS_BLURRED = ['[data-sensitive]', '.screenshot-blur'];

/**
 * Scroll containers that must not drive the viewport height: the job list loads more rows while it
 * scrolls (infinite scroll), so fitting it would keep growing the page.
 */
const FIT_IGNORE = ['.job-table-container'];

/** Upper bound for the grown viewport height, so a long page cannot produce a runaway image. */
const MAX_HEIGHT = Number(process.env.E2E_SCREENSHOTS_MAX_HEIGHT ?? 6000);

function blurCss(extra: string[]): string {
    const selectors = [...new Set([...ALWAYS_BLURRED, ...GLOBAL_BLUR_SELECTORS, ...extra])];
    return `${selectors.join(',\n')} { filter: blur(8px) !important; }\nhtml { scrollbar-width: none; }\n::-webkit-scrollbar { display: none; }`;
}

/** Pixels of content hidden by vertical scroll containers (excluding the ignored ones). */
async function clippedHeight(page: Page): Promise<number> {
    return page.evaluate(ignoreSelectors => {
        let overflow = 0;
        for (const element of Array.from(document.querySelectorAll<HTMLElement>('body *'))) {
            if (ignoreSelectors.some(selector => element.matches(selector))) continue;
            /* Skip elements that are not rendered (closed modals, hidden tabs). */
            if (element.getClientRects().length === 0) continue;
            const style = getComputedStyle(element);
            if (!/(auto|scroll)/.test(style.overflowY)) continue;
            overflow = Math.max(overflow, element.scrollHeight - element.clientHeight);
        }
        return Math.ceil(overflow);
    }, FIT_IGNORE);
}

/**
 * The app lays pages out as `height: 100vh` with an inner scrolling panel, so `fullPage` alone only
 * captures the visible viewport. Growing the viewport re-lays out those panels (they are
 * `flex: 1`) until their content fits. Some panes (the chart grid) grow along with the viewport, so
 * the loop keeps the best height found and stops instead of chasing a height that never fits.
 */
async function fitToContent(page: Page, maxHeight: number): Promise<void> {
    const size = page.viewportSize();
    if (!size) return;
    let height = size.height;
    let clipped = await clippedHeight(page);
    for (let pass = 0; pass < 10 && clipped > 8; pass++) {
        const next = Math.min(maxHeight, height + clipped);
        if (next <= height) break;
        await page.setViewportSize({ width: size.width, height: next });
        /* Re-layout may reveal more content (responsive grids, charts). */
        await page.waitForTimeout(250);
        const nextClipped = await clippedHeight(page);
        if (nextClipped >= clipped) {
            /* Content grew with the viewport: keep the previous, known-good frame. */
            await page.setViewportSize({ width: size.width, height });
            await page.waitForTimeout(250);
            break;
        }
        height = next;
        clipped = nextClipped;
    }
}

for (const shot of SHOTS) {
    test(`screenshot: ${shot.name}`, async ({ page }, testInfo) => {
        test.skip(shot.only !== undefined && !shot.only.includes(testInfo.project.name), 'not captured at this viewport');
        if (USE_MOCKS) {
            await installBaseMocks(page);
            await shot.mock?.(page);
        }
        await page.goto(shot.path);
        if (shot.waitFor) {
            await page.locator(shot.waitFor).first().waitFor({ state: 'visible' });
        }
        await shot.act?.(page);
        if (shot.css) {
            await page.addStyleTag({ content: shot.css });
            await page.waitForTimeout(250);
        }
        if (shot.fitToContent !== false) {
            await fitToContent(page, shot.maxHeight ?? MAX_HEIGHT);
        }
        /* Let charts, skeletons and layout settle before freezing the frame. */
        await page.waitForTimeout(500);

        await page.addStyleTag({ content: blurCss(shot.blur ?? []) });
        const file = path.join(SCREENSHOT_DIR, `${shot.name}-${testInfo.project.name}.png`);
        await page.screenshot({ path: file, fullPage: shot.fullPage ?? true });
        console.log(`Saved ${path.relative(process.cwd(), file)}`);
    });
}
