import { renderHook, act, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { useFilterWatcher } from '../useFilterWatcher';
import { jobsApi } from '../../../../api/ViewerApi';
import { persistenceApi } from '../../../../../../pages/common/api/CommonPersistenceApi';
import { mockSavedConfigs, cleanupMocks, createWrapper } from './testHelpers';

vi.mock('../../../../api/ViewerApi', () => ({
    jobsApi: {
        getWatcherStats: vi.fn(),
        getSystemTimezone: vi.fn().mockResolvedValue({ offset_minutes: 0 })
    }
}));
vi.mock('../../../../../../common/services/NotificationService', () => ({
    notificationService: { requestPermission: vi.fn(), watched: vi.fn(), hasPermission: vi.fn().mockReturnValue(true) }
}));
vi.mock('../../../../../../pages/common/api/CommonPersistenceApi', () => ({
    persistenceApi: { getValue: vi.fn().mockResolvedValue(null), setValue: vi.fn() }
}));

class FakeEventSource {
    static instances: FakeEventSource[] = [];
    url: string;
    onmessage: ((event: { data: string }) => void) | null = null;
    onerror: (() => void) | null = null;
    closed = false;
    constructor(url: string) { this.url = url; FakeEventSource.instances.push(this); }
    close() { this.closed = true; }
    emit(data: string) { this.onmessage?.({ data }); }
}

describe('useFilterWatcher - SSE and watching controls', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        vi.stubGlobal('EventSource', FakeEventSource);
        FakeEventSource.instances = [];
        vi.mocked(jobsApi.getSystemTimezone).mockResolvedValue({ offset_minutes: 0 });
        vi.mocked(persistenceApi.getValue).mockResolvedValue(null);
        vi.mocked(jobsApi.getWatcherStats).mockResolvedValue({ 1: { total: 3, new_items: 2, removed_items: 0 } });
    });
    afterEach(() => {
        cleanupMocks();
        vi.unstubAllGlobals();
    });

    it('handles SSE connected, malformed and write events', async () => {
        vi.useFakeTimers();
        const { wrapper } = createWrapper();
        renderHook(() => useFilterWatcher({ savedConfigs: [mockSavedConfigs[0]] }), { wrapper });
        await act(async () => { await vi.advanceTimersByTimeAsync(200); });
        vi.mocked(jobsApi.getWatcherStats).mockClear();
        const sse = FakeEventSource.instances.at(-1)!;
        expect(sse.url).toBe('/api/jobs/watcher-events');

        vi.mocked(jobsApi.getWatcherStats).mockClear();
        act(() => {
            sse.emit('connected');
            sse.emit('not json');
            sse.onerror?.();
        });
        expect(jobsApi.getWatcherStats).not.toHaveBeenCalled();

        act(() => { sse.emit('{"type":"job_updated"}'); });
        await act(async () => { await vi.advanceTimersByTimeAsync(200); });
        expect(jobsApi.getWatcherStats).toHaveBeenCalled();
    });

    it('stops and restarts watching', async () => {
        const { wrapper } = createWrapper();
        const { result } = renderHook(() => useFilterWatcher({ savedConfigs: [mockSavedConfigs[0]] }), { wrapper });
        await waitFor(() => expect(jobsApi.getWatcherStats).toHaveBeenCalled());
        const sse = FakeEventSource.instances.at(-1)!;

        act(() => { result.current.stopWatching(); });
        expect(result.current.isWatching).toBe(false);
        expect(result.current.lastCheckTime).toBeNull();
        expect(sse.closed).toBe(true);

        act(() => { result.current.startWatching(); });
        expect(result.current.isWatching).toBe(true);
        expect(result.current.lastCheckTime).toBeInstanceOf(Date);
        expect(FakeEventSource.instances.length).toBeGreaterThan(1);
    });

    it('falls back to local timezone and tolerates watcher stat errors', async () => {
        vi.mocked(jobsApi.getSystemTimezone).mockRejectedValue(new Error('offline'));
        vi.mocked(jobsApi.getWatcherStats).mockRejectedValue(new Error('stats failed'));
        const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
        const { wrapper } = createWrapper();
        renderHook(() => useFilterWatcher({ savedConfigs: [mockSavedConfigs[0]] }), { wrapper });
        await waitFor(() => expect(errorSpy).toHaveBeenCalled());
        errorSpy.mockRestore();
    });
});
