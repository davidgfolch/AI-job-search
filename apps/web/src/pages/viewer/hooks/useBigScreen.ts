import { useEffect, useState } from 'react';

// Matches the mobile breakpoint in Viewer.css: above it the panels sit side by side.
export const BIG_SCREEN_QUERY = '(min-width: 769px)';

const matches = (query: string): boolean => typeof window.matchMedia === 'function' && window.matchMedia(query).matches;

export function useBigScreen(query = BIG_SCREEN_QUERY): boolean {
    const [big, setBig] = useState(() => matches(query));
    useEffect(() => {
        if (typeof window.matchMedia !== 'function') return;
        const mql = window.matchMedia(query);
        const onChange = () => setBig(mql.matches);
        onChange();
        mql.addEventListener('change', onChange);
        return () => mql.removeEventListener('change', onChange);
    }, [query]);
    return big;
}
