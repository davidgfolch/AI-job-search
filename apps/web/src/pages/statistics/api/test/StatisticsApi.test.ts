import { describe, it, expect, vi, beforeEach } from 'vitest';
import {
    getHistoryStats, getSourcesByDate, getSourcesByHour,
    getSourcesByWeekday, getFilterConfigStats, getKeywordStats, getSkillDemandStats
} from '../StatisticsApi';

const mockApiClient = vi.hoisted(() => ({ get: vi.fn() }));

vi.mock('../../../common/api/ApiClient', () => ({ default: mockApiClient }));

const START = '2024-01-01';
const END = '2024-12-31';

describe('StatisticsApi', () => {
    beforeEach(() => vi.clearAllMocks());

    const call_cases = [
        { fn: getHistoryStats,      endpoint: '/statistics/history',        name: 'getHistoryStats' },
        { fn: getSourcesByDate,     endpoint: '/statistics/sources-date',    name: 'getSourcesByDate' },
        { fn: getSourcesByHour,     endpoint: '/statistics/sources-hour',    name: 'getSourcesByHour' },
        { fn: getSourcesByWeekday,  endpoint: '/statistics/sources-weekday', name: 'getSourcesByWeekday' },
        { fn: getFilterConfigStats, endpoint: '/statistics/filter-configs',  name: 'getFilterConfigStats' },
        { fn: getKeywordStats,      endpoint: '/statistics/keywords',       name: 'getKeywordStats' },
    ] as const;

    it.each(call_cases)('$name calls correct endpoint without date params', async ({ fn, endpoint }) => {
        mockApiClient.get.mockResolvedValue({ data: [] });
        await fn();
        expect(mockApiClient.get).toHaveBeenCalledWith(endpoint, { params: {} });
    });

    it.each(call_cases)('$name passes date params as plain object', async ({ fn, endpoint }) => {
        mockApiClient.get.mockResolvedValue({ data: [] });
        await fn(START, END);
        expect(mockApiClient.get).toHaveBeenCalledWith(endpoint, {
            params: { start_date: START, end_date: END },
        });
    });

    it.each(call_cases)('$name propagates errors', async ({ fn }) => {
        mockApiClient.get.mockRejectedValue(new Error('API error'));
        await expect(fn()).rejects.toThrow('API error');
    });

    it('getKeywordStats unwraps items from the response envelope', async () => {
        const items = [{ date: '2026-11-19', site: 'Indeed', keyword: 'python', duplicates: 2, duplicate_ids: '1,2' }];
        mockApiClient.get.mockResolvedValue({ data: { items, truncated: true } });
        await expect(getKeywordStats(START, END)).resolves.toEqual(items);
        expect(mockApiClient.get).toHaveBeenCalledWith('/statistics/keywords', { params: { start_date: START, end_date: END } });
    });

    it('getSkillDemandStats sends scope, category and top-N with the date filters', async () => {
        mockApiClient.get.mockResolvedValue({ data: { items: [], categories: ['All'] } });
        await getSkillDemandStats(START, END, true, 'all', 'Backend', 25);
        expect(mockApiClient.get).toHaveBeenCalledWith('/statistics/skills', {
            params: { start_date: START, end_date: END, include_old_jobs: true, mode: 'all', category: 'Backend', limit: 25 },
        });
    });

    it('getSkillDemandStats defaults to required skills, all categories and top 50', async () => {
        mockApiClient.get.mockResolvedValue({ data: { items: [], categories: ['All'] } });
        await getSkillDemandStats();
        expect(mockApiClient.get).toHaveBeenCalledWith('/statistics/skills', {
            params: { mode: 'required', category: 'All', limit: 50 },
        });
    });

    it('getSkillDemandStats tolerates a bare array response', async () => {
        const items = [{ name: 'Python', count: 4, category: 'Backend' }];
        mockApiClient.get.mockResolvedValue({ data: items });
        await expect(getSkillDemandStats()).resolves.toEqual({ items, categories: ['All'] });
    });
});
