import { act, renderHook } from '@testing-library/react';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { useBigScreen, BIG_SCREEN_QUERY } from '../useBigScreen';

let wide = true;
let listeners: Array<() => void> = [];

const mockMatchMedia = () => {
    window.matchMedia = ((query: string) => ({
        media: query,
        get matches() { return wide; },
        onchange: null,
        addEventListener: (_type: string, listener: () => void) => { listeners.push(listener); },
        removeEventListener: (_type: string, listener: () => void) => { listeners = listeners.filter(l => l !== listener); },
        addListener: () => {},
        removeListener: () => {},
        dispatchEvent: () => false,
    })) as unknown as typeof window.matchMedia;
};

const resize = async (isWide: boolean) => {
    wide = isWide;
    await act(async () => listeners.forEach(listener => listener()));
};

describe('useBigScreen', () => {
    afterEach(() => {
        delete (window as { matchMedia?: typeof window.matchMedia }).matchMedia;
        listeners = [];
        wide = true;
    });

    it('queries the big-screen breakpoint', () => {
        const queries: string[] = [];
        window.matchMedia = (query => { queries.push(query); return { matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() } as unknown as MediaQueryList; }) as typeof window.matchMedia;
        renderHook(() => useBigScreen());
        expect(queries).toContain(BIG_SCREEN_QUERY);
    });

    it('starts from the current match', () => {
        wide = true;
        mockMatchMedia();
        expect(renderHook(() => useBigScreen()).result.current).toBe(true);
        listeners = [];
        wide = false;
        expect(renderHook(() => useBigScreen()).result.current).toBe(false);
    });

    it('follows viewport changes through the media query listener', async () => {
        mockMatchMedia();
        const { result } = renderHook(() => useBigScreen());
        expect(result.current).toBe(true);
        await resize(false);
        expect(result.current).toBe(false);
        await resize(true);
        expect(result.current).toBe(true);
    });
});
