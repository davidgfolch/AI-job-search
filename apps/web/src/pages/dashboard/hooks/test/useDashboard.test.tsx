import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React from 'react';
import { useDashboard, REFRESH_INTERVAL_MS } from '../useDashboard';

const mockApiClient = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../../common/api/ApiClient', () => ({ default: mockApiClient }));

describe('useDashboard', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        mockApiClient.get.mockResolvedValue({ data: {} });
    });

    it('exposes refresh interval constant', () => {
        expect(REFRESH_INTERVAL_MS).toBe(30000);
    });

    it('returns a query object', () => {
        const wrapper = ({ children }: { children: React.ReactNode }) => (
            <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
        );
        const { result } = renderHook(() => useDashboard(), { wrapper });
        expect(result.current).toBeDefined();
    });
});