import '@testing-library/jest-dom';
import { beforeEach } from 'vitest';

// Polyfill ResizeObserver for jsdom
if (typeof global.ResizeObserver === 'undefined') {
    class ResizeObserver {
        callback: ResizeObserverCallback;
        constructor(callback: ResizeObserverCallback) {
            this.callback = callback;
        }
        observe(target: Element) {
            // Trigger callback immediately for testing
            this.callback([{ target, contentRect: { height: target.scrollHeight, width: target.clientWidth } }] as unknown as ResizeObserverEntry[], this);
        }
        unobserve() {}
        disconnect() {}
    }
    global.ResizeObserver = ResizeObserver as unknown as typeof globalThis.ResizeObserver;
}

// Polyfill IntersectionObserver for jsdom
if (typeof global.IntersectionObserver === 'undefined') {
    class IntersectionObserver {
        callback: IntersectionObserverCallback;
        constructor(callback: IntersectionObserverCallback) {
            this.callback = callback;
        }
        observe() {}
        unobserve() {}
        disconnect() {}
    }
    global.IntersectionObserver = IntersectionObserver as unknown as typeof globalThis.IntersectionObserver;
}

// jsdom 31.2+ implements matchMedia, so its default viewport (1024px) makes useBigScreen
// report a wide screen and changes the initial form state. Pin a narrow default instead,
// so tests do not depend on the jsdom version.
const matchMediaMock = (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
});

Object.defineProperty(window, 'matchMedia', { configurable: true, writable: true, value: matchMediaMock });

const localStorageMock = (() => {
    let store: Record<string, string> = {};
    return {
        getItem: (key: string) => store[key] || null,
        setItem: (key: string, value: string) => {
            store[key] = value.toString();
        },
        clear: () => {
            store = {};
        },
        removeItem: (key: string) => {
            delete store[key];
        }
    };
})();

Object.defineProperty(window, 'localStorage', { value: localStorageMock });

beforeEach(() => {
    window.localStorage.clear();
});
