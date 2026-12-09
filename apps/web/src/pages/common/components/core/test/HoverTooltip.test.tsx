import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import type { ComponentProps } from 'react';
import HoverTooltip from '../HoverTooltip';

const CONTENT = 'Called the recruiter\nAsked about the salary range';

const trigger = () => screen.getByText('📝');

const openTooltip = (showDelay = 150) => {
    fireEvent.mouseEnter(trigger());
    act(() => { vi.advanceTimersByTime(showDelay); });
};

describe('HoverTooltip', () => {
    beforeEach(() => vi.useFakeTimers());
    afterEach(() => vi.useRealTimers());

    const renderTooltip = (props: Partial<ComponentProps<typeof HoverTooltip>> = {}) => render(
        <HoverTooltip content={CONTENT} showDelay={150} preserveWhitespace {...props}>
            <span>📝</span>
        </HoverTooltip>
    );

    it('keeps the card hidden until the pointer rests on the trigger', () => {
        renderTooltip();
        fireEvent.mouseEnter(trigger());
        act(() => { vi.advanceTimersByTime(149); });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

        act(() => { vi.advanceTimersByTime(1); });
        expect(screen.getByRole('tooltip')).toBeInTheDocument();
    });

    it('renders the content with its newlines preserved', () => {
        renderTooltip();
        openTooltip();
        expect(screen.getByRole('tooltip').textContent).toBe(CONTENT);
        expect(screen.getByRole('tooltip').style.whiteSpace).toBe('pre-wrap');
    });

    it('renders the card in a portal, outside any clipping ancestor', () => {
        renderTooltip();
        openTooltip();
        expect(document.body).toContainElement(screen.getByRole('tooltip'));
    });

    it('describes the trigger while the card is open', () => {
        renderTooltip();
        openTooltip();
        expect(trigger().parentElement).toHaveAttribute('aria-describedby', screen.getByRole('tooltip').id);
    });

    it('closes on mouse leave after the grace period', () => {
        renderTooltip();
        openTooltip();
        fireEvent.mouseLeave(trigger());
        expect(screen.getByRole('tooltip')).toBeInTheDocument();
        act(() => { vi.advanceTimersByTime(150); });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });

    it('stays open while the pointer moves onto the card', () => {
        renderTooltip();
        openTooltip();
        fireEvent.mouseLeave(trigger());
        fireEvent.mouseEnter(screen.getByRole('tooltip'));
        act(() => { vi.advanceTimersByTime(150); });
        expect(screen.getByRole('tooltip')).toBeInTheDocument();
    });

    it('closes when the page scrolls under the trigger', () => {
        renderTooltip();
        openTooltip();
        fireEvent.scroll(window);
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });

    it('closes on Escape', () => {
        renderTooltip();
        openTooltip();
        fireEvent.keyDown(document, { key: 'Escape' });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });

    it('renders the trigger alone when there is no content', () => {
        renderTooltip({ content: null });
        fireEvent.mouseEnter(trigger());
        act(() => { vi.advanceTimersByTime(500); });
        expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
        expect(trigger()).not.toHaveAttribute('aria-describedby');
    });

    it('does not forward clicks inside the card to the trigger ancestors', () => {
        const onAncestorClick = vi.fn();
        render(
            <div onClick={onAncestorClick}>
                <HoverTooltip content={<button type="button">card action</button>}>
                    <span>📝</span>
                </HoverTooltip>
            </div>
        );
        fireEvent.mouseEnter(trigger());
        fireEvent.click(screen.getByRole('button', { name: 'card action' }));
        expect(onAncestorClick).not.toHaveBeenCalled();
    });

    it('keeps the trigger own handlers working', () => {
        const onMouseEnter = vi.fn();
        render(
            <HoverTooltip content="details">
                <span onMouseEnter={onMouseEnter}>📝</span>
            </HoverTooltip>
        );
        fireEvent.mouseEnter(trigger());
        expect(onMouseEnter).toHaveBeenCalledTimes(1);
    });
});
