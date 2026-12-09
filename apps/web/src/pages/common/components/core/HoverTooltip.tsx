import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import './HoverTooltip.css';

interface HoverTooltipProps {
    content: ReactNode;
    children: ReactNode;
    /** Preferred side of the trigger; flips to the other side when it would leave the viewport. */
    placement?: 'top' | 'bottom';
    /** Milliseconds the pointer must rest on the trigger before the card appears. */
    showDelay?: number;
    /** Grace period before closing, so the pointer can travel from the trigger onto the card. */
    hideDelay?: number;
    /** Extra class on the card, for content-specific formatting (markdown, links). */
    className?: string;
    /** Keep the content's own newlines (plain text from a textarea) instead of collapsing them. */
    preserveWhitespace?: boolean;
}

const GAP = 8;
const VIEWPORT_MARGIN = 10;
const Z_INDEX = 10000;

/**
 * Hover card shared by every "hover to see more" surface (skill pills, job list badges).
 *
 * The card is rendered in a portal with `position: fixed` and measured against the trigger, so a
 * scrolling or `overflow: hidden` ancestor cannot clip it, and the pointer can move onto the card
 * (its links stay clickable) thanks to the close grace period.
 */
export default function HoverTooltip({ content, children, placement = 'bottom', showDelay = 0, hideDelay = 150, className = '', preserveWhitespace = false }: HoverTooltipProps) {
    const anchorRef = useRef<HTMLSpanElement>(null);
    const bubbleRef = useRef<HTMLDivElement>(null);
    const showTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
    const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
    const [isOpen, setIsOpen] = useState(false);
    const [position, setPosition] = useState<{ top: number; left: number } | null>(null);
    const tooltipId = useId();
    const hasContent = content !== null && content !== undefined && content !== false && content !== '';

    const clearTimers = useCallback(() => {
        if (showTimer.current) { clearTimeout(showTimer.current); showTimer.current = null; }
        if (hideTimer.current) { clearTimeout(hideTimer.current); hideTimer.current = null; }
    }, []);

    const close = useCallback(() => {
        clearTimers();
        setIsOpen(false);
        setPosition(null);
    }, [clearTimers]);

    const scheduleShow = useCallback((anchor: HTMLSpanElement) => {
        anchorRef.current = anchor;
        clearTimers();
        if (showDelay > 0) showTimer.current = setTimeout(() => setIsOpen(true), showDelay);
        else setIsOpen(true);
    }, [clearTimers, showDelay]);

    const scheduleHide = useCallback(() => {
        clearTimers();
        hideTimer.current = setTimeout(close, hideDelay);
    }, [clearTimers, close, hideDelay]);

    useEffect(() => clearTimers, [clearTimers]);

    // Measure the mounted card: prefer the requested side, flip when it does not fit, then clamp
    // horizontally instead of letting it overflow the window.
    useLayoutEffect(() => {
        if (!isOpen) return;
        const anchor = anchorRef.current?.getBoundingClientRect();
        const bubble = bubbleRef.current?.getBoundingClientRect();
        if (!anchor || !bubble) return;
        const fitsBelow = anchor.bottom + GAP + bubble.height <= window.innerHeight - VIEWPORT_MARGIN;
        const fitsAbove = anchor.top - GAP - bubble.height >= VIEWPORT_MARGIN;
        let top: number;
        if (placement === 'top') {
            if (fitsAbove) top = anchor.top - GAP - bubble.height;
            else if (fitsBelow) top = anchor.bottom + GAP;
            else top = anchor.top > window.innerHeight - anchor.bottom ? VIEWPORT_MARGIN : anchor.bottom + GAP;
        } else if (fitsBelow) {
            top = anchor.bottom + GAP;
        } else if (fitsAbove) {
            top = anchor.top - GAP - bubble.height;
        } else {
            top = window.innerHeight - anchor.bottom > anchor.top ? anchor.bottom + GAP : VIEWPORT_MARGIN;
        }
        const centeredLeft = anchor.left + anchor.width / 2 - bubble.width / 2;
        const left = Math.max(VIEWPORT_MARGIN, Math.min(centeredLeft, window.innerWidth - bubble.width - VIEWPORT_MARGIN));
        setPosition({ top, left });
    }, [isOpen, content, placement]);

    // The trigger moves when anything scrolls around it, so the card closes rather than drifting
    // away; scrolling the card itself is allowed.
    useEffect(() => {
        if (!isOpen) return;
        const onScroll = (event: Event) => {
            const target = event.target;
            if (target instanceof Node && bubbleRef.current?.contains(target)) return;
            close();
        };
        const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') close(); };
        window.addEventListener('scroll', onScroll, true);
        window.addEventListener('resize', close);
        document.addEventListener('keydown', onKeyDown);
        return () => {
            window.removeEventListener('scroll', onScroll, true);
            window.removeEventListener('resize', close);
            document.removeEventListener('keydown', onKeyDown);
        };
    }, [isOpen, close]);

    if (!hasContent) return <>{children}</>;

    return (
        <>
            <span
                ref={anchorRef}
                className="hover-tooltip-anchor"
                aria-describedby={isOpen ? tooltipId : undefined}
                onMouseEnter={(event: MouseEvent<HTMLSpanElement>) => scheduleShow(event.currentTarget)}
                onMouseLeave={scheduleHide}
                onMouseDown={close}
            >
                {children}
            </span>
            {isOpen && createPortal(
                <div
                    id={tooltipId}
                    ref={bubbleRef}
                    role="tooltip"
                    className={`hover-tooltip${className ? ` ${className}` : ''}`}
                    style={{
                        position: 'fixed',
                        top: position?.top ?? 0,
                        left: position?.left ?? 0,
                        zIndex: Z_INDEX,
                        visibility: position ? 'visible' : 'hidden',
                        whiteSpace: preserveWhitespace ? 'pre-wrap' : undefined,
                        overflowWrap: preserveWhitespace ? 'anywhere' : undefined,
                    }}
                    onMouseEnter={clearTimers}
                    onMouseLeave={scheduleHide}
                    onClick={(event) => event.stopPropagation()}
                >
                    {content}
                </div>,
                document.body,
            )}
        </>
    );
}
