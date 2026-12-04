import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import './HoverTooltip.css';

interface HoverTooltipProps {
    content: ReactNode;
    children: ReactNode;
    /** Milliseconds the pointer must rest on the anchor before the bubble appears. */
    delay?: number;
}

const GAP = 8;
const VIEWPORT_MARGIN = 8;

/**
 * Hover tooltip for short, multi-line text.
 *
 * The bubble is rendered in a portal with `position: fixed`, so an ancestor with `overflow: auto`
 * (the job list scroller, a table cell) cannot clip it, and `white-space: pre-wrap` renders the
 * newlines of the content exactly like the browser does, instead of relying on the native
 * `title` tooltip (which differs between browsers).
 */
export default function HoverTooltip({ content, children, delay = 150 }: HoverTooltipProps) {
    const anchorRef = useRef<HTMLSpanElement>(null);
    const bubbleRef = useRef<HTMLDivElement>(null);
    const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const [isOpen, setIsOpen] = useState(false);
    const [position, setPosition] = useState<{ top: number; left: number } | null>(null);
    const tooltipId = useId();

    const cancelTimer = useCallback(() => {
        if (timerRef.current) { clearTimeout(timerRef.current); timerRef.current = null; }
    }, []);

    const hide = useCallback(() => {
        cancelTimer();
        setIsOpen(false);
        setPosition(null);
    }, [cancelTimer]);

    const show = useCallback(() => {
        cancelTimer();
        timerRef.current = setTimeout(() => setIsOpen(true), delay);
    }, [cancelTimer, delay]);

    useEffect(() => cancelTimer, [cancelTimer]);

    // Measure the bubble once it is mounted: prefer above the anchor, flip below when it would
    // leave the viewport, and clamp horizontally instead of letting it overflow the window.
    useLayoutEffect(() => {
        if (!isOpen) return;
        const anchor = anchorRef.current?.getBoundingClientRect();
        const bubble = bubbleRef.current?.getBoundingClientRect();
        if (!anchor || !bubble) return;
        let top = anchor.top - bubble.height - GAP;
        if (top < VIEWPORT_MARGIN) top = Math.min(anchor.bottom + GAP, window.innerHeight - bubble.height - VIEWPORT_MARGIN);
        const centeredLeft = anchor.left + anchor.width / 2 - bubble.width / 2;
        const left = Math.max(VIEWPORT_MARGIN, Math.min(centeredLeft, window.innerWidth - bubble.width - VIEWPORT_MARGIN));
        setPosition({ top, left });
    }, [isOpen, content]);

    // The anchor moves when anything scrolls (the list scrolls under the pointer), so the bubble
    // hides instead of drifting away from the badge it describes.
    useEffect(() => {
        if (!isOpen) return;
        const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') hide(); };
        window.addEventListener('scroll', hide, true);
        window.addEventListener('resize', hide);
        document.addEventListener('keydown', onKeyDown);
        return () => {
            window.removeEventListener('scroll', hide, true);
            window.removeEventListener('resize', hide);
            document.removeEventListener('keydown', onKeyDown);
        };
    }, [isOpen, hide]);

    return (
        <>
            <span
                ref={anchorRef}
                className="hover-tooltip-anchor"
                aria-describedby={isOpen ? tooltipId : undefined}
                onMouseEnter={show}
                onMouseLeave={hide}
                onMouseDown={hide}
            >
                {children}
            </span>
            {isOpen && createPortal(
                <div
                    id={tooltipId}
                    ref={bubbleRef}
                    role="tooltip"
                    className="hover-tooltip"
                    style={{ top: position?.top ?? 0, left: position?.left ?? 0, visibility: position ? 'visible' : 'hidden' }}
                >
                    {content}
                </div>,
                document.body,
            )}
        </>
    );
}
