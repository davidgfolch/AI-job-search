import { describe, it, expect, vi, beforeEach } from 'vitest';
import { dashboardApi } from '../DashboardApi';

const mockApiClient = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../../common/api/ApiClient', () => ({ default: mockApiClient }));

describe('DashboardApi', () => {
    beforeEach(() => vi.clearAllMocks());

    it('getServicesStatus calls /dashboard/services', async () => {
        mockApiClient.get.mockResolvedValue({ data: { services: [], infrastructure: [], llmBackend: 'ollama', deployment: 'docker', timestamp: 't' } });
        const result = await dashboardApi.getServicesStatus();
        expect(mockApiClient.get).toHaveBeenCalledWith('/dashboard/services');
        expect(result.llmBackend).toBe('ollama');
    });
});