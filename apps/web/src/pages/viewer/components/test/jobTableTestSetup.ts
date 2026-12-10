import { act } from '@testing-library/react';
import { createRef } from 'react';
import { vi } from 'vitest';
import { createMockJobs } from '../../test/test-utils';

export const mockJobs = createMockJobs(2, {
    required_technologies: 'React',
    optional_technologies: 'Python',
});

export const observerState: { callback: IntersectionObserverCallback | null; nodes: Element[] } = { callback: null, nodes: [] };

export const installIntersectionObserverMock = () => {
    observerState.callback = null;
    observerState.nodes = [];
    globalThis.IntersectionObserver = vi.fn(function(this: IntersectionObserver, callback: IntersectionObserverCallback) {
        observerState.callback = callback;
        return {
            observe: vi.fn((node: Element) => { observerState.nodes.push(node); }),
            unobserve: vi.fn(),
            disconnect: vi.fn(),
            root: null,
            rootMargin: '',
            thresholds: [],
            takeRecords: () => [],
        };
    }) as unknown as typeof IntersectionObserver;
};

export const scrollToBottom = () => act(() => {
    observerState.callback!([{ isIntersecting: true, target: observerState.nodes[0] } as IntersectionObserverEntry], {} as IntersectionObserver);
});

/** Places the end of the list `bottom` pixels from the top of the viewport. */
export const setSentinelBottom = (sentinel: HTMLElement, bottom: number) => {
    sentinel.getBoundingClientRect = () => ({ bottom, width: 100, height: 1, top: bottom - 1, left: 0, right: 100, x: 0, y: bottom - 1, toJSON: () => ({}) }) as DOMRect;
};

export const ON_SCREEN_BOTTOM = 500;
export const OFF_SCREEN_BOTTOM = 5000;

export const defaultProps = {
    jobs: mockJobs,
    selectedJob: null,
    onJobSelect: vi.fn(),
    selectedIds: new Set<number>(),
    selectionMode: 'none' as const,
    onToggleSelectJob: vi.fn(),
    onToggleSelectAll: vi.fn(),
    containerRef: createRef<HTMLDivElement>(),
};
