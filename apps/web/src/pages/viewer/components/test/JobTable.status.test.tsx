import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import JobTable from "../JobTable";
import { createMockJobs } from "../../test/test-utils";
import { defaultProps, installIntersectionObserverMock } from './jobTableTestSetup';

describe('JobTable status column', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        Element.prototype.scrollIntoView = vi.fn();
        installIntersectionObserverMock();
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('renders the active status flags as icon badges in the status column', () => {
        const jobs = createMockJobs(1, { comments: null, ai_enriched: false, flagged: true, like: true, discarded: true });
        const { container } = render(<JobTable {...defaultProps} jobs={jobs} />);

        const badges = [...container.querySelectorAll('tbody td.status-column .status-badge')];
        expect(badges.map(badge => [badge.textContent, badge.getAttribute('title'), badge.className])).toEqual([
            ['🚩', 'Flagged', 'status-badge status-flagged'],
            ['❤️', 'Like', 'status-badge status-like'],
            ['❌', 'Discarded', 'status-badge status-discarded'],
        ]);
    });

    it('shows the comment text in a tooltip, keeping its line breaks', () => {
        const jobs = createMockJobs(1, { comments: 'Called the recruiter\nAsked about the salary range' });
        const { container } = render(<JobTable {...defaultProps} jobs={jobs} />);

        fireEvent.mouseEnter(container.querySelector('tbody td.status-column .status-comments')!);
        act(() => { vi.advanceTimersByTime(150); });
        expect(screen.getByRole('tooltip').textContent).toBe('Called the recruiter\nAsked about the salary range');
    });

    it('hides the badges for the flags the pill filters already constrain', () => {
        const jobs = createMockJobs(1, { comments: null, ai_enriched: false, flagged: true, applied: true, closed: true });
        const { container } = render(<JobTable {...defaultProps} jobs={jobs} filters={{ flagged: true, applied: false }} />);

        const badges = [...container.querySelectorAll('tbody td.status-column .status-badge')];
        expect(badges.map(badge => badge.textContent)).toEqual(['🔒']);
    });

    it('collapses every interview stage into one badge with the stage count and a tooltip', () => {
        const jobs = createMockJobs(1, {
            comments: null,
            ai_enriched: false,
            interview_rh: true,
            interview: true,
            interview_technical_test: true,
        });
        const { container } = render(<JobTable {...defaultProps} jobs={jobs} />);

        const badges = [...container.querySelectorAll('tbody td.status-column .status-badge')];
        expect(badges).toHaveLength(1);
        expect(badges[0]).toHaveClass('status-interview');
        expect(badges[0].textContent).toBe('3');
        expect(badges[0]).toHaveAttribute('title', 'Interviews: Interview (RH), Interview, Technical Test');
    });
});

describe('JobTable column layout', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        Element.prototype.scrollIntoView = vi.fn();
        installIntersectionObserverMock();
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('renders location and modality columns right after company', () => {
        const { container } = render(<JobTable {...defaultProps} />);
        expect([...container.querySelectorAll('thead th')].map(th => th.textContent)).toEqual(['', 'Salary', 'Title', 'Company', 'Location', 'Modality', 'Status', 'Created']);
        const cell = container.querySelector('tbody td.location-column') as HTMLTableCellElement;
        expect([cell.textContent, cell.title]).toEqual(['Remote', 'Remote']);
    });

    it.each([[['REMOTE', 'HYBRID', 'ON_SITE'], ['R', 'H', 'O']], [null, ['-']]])('renders modality %s as badges %s', (modality, badges) => {
        const jobs = createMockJobs(1, { location: null, modality });
        const { container } = render(<JobTable {...defaultProps} jobs={jobs} />);
        const rendered = [...container.querySelectorAll('.modality-badge')];
        expect(container.querySelector('tbody td.location-column')?.textContent).toBe('-');
        expect(rendered.map(badge => badge.textContent)).toEqual(modality ? badges : []);
        expect(rendered.map(badge => badge.getAttribute('title'))).toEqual(modality ?? []);
        expect(container.querySelector('tbody td.modality-column')?.textContent).toBe(modality ? badges.join('') : '-');
    });

    describe('status column width', () => {
        const statusColWidth = (container: HTMLElement) => (container.querySelector('#job-table') as HTMLElement).style.getPropertyValue('--status-col-width');
        const quietJobs = (count: number) => createMockJobs(count, { comments: null, ai_enriched: false });

        it('sizes the column from the busiest visible row, not the current one', () => {
            const jobs = quietJobs(2);
            jobs[0] = { ...jobs[0], flagged: true, like: true };
            jobs[1] = { ...jobs[1], flagged: true };
            const { container } = render(<JobTable {...defaultProps} jobs={jobs} />);

            // 20px per badge, 4px between them and the cell's 16px horizontal padding.
            expect(statusColWidth(container)).toBe('60px');
        });

        it('counts the comments badge as a badge of its own', () => {
            const [withComments] = createMockJobs(1, { comments: 'Called the recruiter', ai_enriched: false });
            const { container } = render(<JobTable {...defaultProps} jobs={[withComments]} />);

            expect(statusColWidth(container)).toBe('36px');
        });

        it('leaves only the cell padding when no row has a badge, so the CSS floor applies', () => {
            const { container } = render(<JobTable {...defaultProps} jobs={quietJobs(2)} />);

            expect(statusColWidth(container)).toBe('12px');
        });

        it('stops at the 276px a full 11-badge row needs', () => {
            const [loaded] = createMockJobs(1, {
                comments: 'Called the recruiter',
                flagged: true, like: true, ignored: true, seen: true, applied: true, discarded: true, closed: true,
                interview_rh: true, interview_tech: true, ai_enriched: true, easy_apply: true,
            });
            const { container } = render(<JobTable {...defaultProps} jobs={[loaded]} />);

            expect(container.querySelectorAll('tbody td.status-column .status-badge')).toHaveLength(11);
            expect(statusColWidth(container)).toBe('276px');
        });

        it('narrows again when a filter hides a flag from every row', () => {
            const [flagged] = quietJobs(1).map(job => ({ ...job, flagged: true, like: true }));
            const { container, rerender } = render(<JobTable {...defaultProps} jobs={[flagged]} />);
            expect(statusColWidth(container)).toBe('60px');

            rerender(<JobTable {...defaultProps} jobs={[flagged]} filters={{ flagged: true }} />);

            expect(statusColWidth(container)).toBe('36px');
        });
    });
});
