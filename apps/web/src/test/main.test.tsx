import { describe, it, expect, vi, beforeEach } from 'vitest';

const render = vi.fn();
const reload = vi.fn();
vi.mock('react-dom/client', () => ({ createRoot: vi.fn(() => ({ render })) }));
vi.stubGlobal('location', { reload });

const listeners = new Map<string, (event?: unknown) => void>();
const addEventListener = vi.fn((type: string, listener: (event?: unknown) => void) => {
  listeners.set(type, listener);
});
vi.stubGlobal('addEventListener', addEventListener);

describe('main entry point', () => {
  beforeEach(() => {
    vi.resetModules();
    listeners.clear();
    addEventListener.mockClear();
    render.mockClear();
    reload.mockClear();
    sessionStorage.clear();
    document.body.innerHTML = '<div id="root"></div>';
  });

  it('mounts App into the root element', async () => {
    await import('../main.tsx');
    expect(render).toHaveBeenCalledTimes(1);
    expect(document.getElementById('root')).toBeInTheDocument();
  });

  it('reloads once on vite:preloadError', async () => {
    await import('../main.tsx');
    listeners.get('vite:preloadError')?.();
    expect(reload).toHaveBeenCalledTimes(1);
    listeners.get('vite:preloadError')?.();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('reloads on stale-chunk unhandled rejections only', async () => {
    await import('../main.tsx');
    const handler = listeners.get('unhandledrejection')!;
    handler({ reason: new Error('unrelated failure') });
    expect(reload).not.toHaveBeenCalled();
    handler({ reason: new Error('dynamically imported module failed') });
    expect(reload).toHaveBeenCalledTimes(1);
    handler({ reason: 'Outdated Optimize Dep' });
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
