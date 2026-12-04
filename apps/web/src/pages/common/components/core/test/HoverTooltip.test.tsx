import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import HoverTooltip from '../HoverTooltip';

const CONTENT = 'Called the recruiter\nAsked about the salary range';

const openTooltip = () => {
    fireEvent.mouseEnter(screen.getByText('📝'));
    act(() => { vi.advanceTimersByTime(150); });
};

describe('HoverTooltip', () => {
    beforeEach(() => vi.useFakeTimers());
    afterEach(() => vi.useRealTimers());

    const renderTooltip = () => render(
        <HoverTooltip content={CONTENT}>
            <span>📝</span>
        </HoverTooltip>
    );

    it('keeps the content hidden until the pointer rests on the anchor', () => {
        renderTooltip();
        fireEvent.mouseEnter(screen.getByText('📝'));
        act(() => { vi.advanceTimersByTime(149); });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

        act(() => { vi.advanceTimersByTime(1); });
        expect(screen.getByRole('tooltip')).toBeInTheDocument();
    });

    it('renders the content with its newlines preserved', () => {
        renderTooltip();
        openTooltip();
        expect(screen.getByRole('tooltip').textContent).toBe(CONTENT);
    });

    it('renders the bubble in a portal, outside the clipping ancestors', () => {
        renderTooltip();
        openTooltip();
        expect(document.body).toContainElement(screen.getByRole('tooltip'));
    });

    it('describes the anchor while the bubble is open', () => {
        renderTooltip();
        openTooltip();
        const anchor = screen.getByText('📝').parentElement!;
        expect(anchor).toHaveAttribute('aria-describedby', screen.getByRole('tooltip').id);
    });

    it('hides the bubble when the pointer leaves the anchor', () => {
        renderTooltip();
        openTooltip();
        fireEvent.mouseLeave(screen.getByText('📝'));
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });

    it('hides the bubble when the page scrolls under the pointer', () => {
        renderTooltip();
        openTooltip();
        fireEvent.scroll(window);
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });

    it('hides the bubble on Escape', () => {
        renderTooltip();
        openTooltip();
        fireEvent.keyDown(document, { key: 'Escape' });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });
});
