import { describe, it, expect, vi } from 'vitest';
import { renderHook, waitFor, act } from '@testing-library/react';
import { useLearnList, type Skill } from '../useLearnList';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React from 'react';

const mockClient = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }));
vi.mock('axios', () => ({ default: { create: vi.fn(() => mockClient) } }));

const mockSkills: Skill[] = [
    { name: 'React', description: 'Frontend lib', learningPath: [], disabled: false },
    { name: 'Node', description: 'Backend runtime', learningPath: [{ url: 'Basics', source: 'llm' }], disabled: true },
    { name: 'EmptySkill', description: '', learningPath: [], disabled: false },
];

const createWrapper = () => {
    const queryClient = new QueryClient({
        defaultOptions: {
            queries: { retry: false, gcTime: 0, staleTime: 0, retryDelay: 0 }
        }
    });
    return {
        queryClient,
        wrapper: ({ children }: { children: React.ReactNode }) => (
            <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
        )
    };
};

const cachedSkills = (queryClient: QueryClient): { items: Skill[]; total: number } => {
    const data = queryClient.getQueryData<{ pages: { items: Skill[]; total: number }[] }>(['skills', {}]);
    return { items: data?.pages.flatMap(page => page.items) ?? [], total: data?.pages[0]?.total ?? 0 };
};

const setupHook = async (mockData: Skill[] | Error = mockSkills) => {
    vi.clearAllMocks();
    if (mockData instanceof Error) mockClient.get.mockRejectedValue(mockData);
    else mockClient.get.mockResolvedValue({ data: { items: mockData, total: mockData.length, page: 1, size: 100 } });

    const { queryClient, wrapper } = createWrapper();
    const utils = renderHook(() => useLearnList(), { wrapper });
    await waitFor(() => expect(utils.result.current.isLoading).toBe(false), { timeout: 1000, interval: 10 });
    return { ...utils, queryClient };
};

describe('useLearnList', () => {
    it('should fetch skills on mount', async () => {
        const { result } = await setupHook();
        expect(result.current.learnList).toEqual(mockSkills);
        expect(result.current.error).toBeNull();
        expect(mockClient.get).toHaveBeenCalledWith('/skills?page=1&size=500');
    });

    it('should handle fetch error', async () => {
        const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
        const { result } = await setupHook(new Error('Fetch failed'));
        expect(result.current.error).toBe('Failed to load skills from database');
        expect(result.current.learnList).toEqual([]);
        consoleSpy.mockRestore();
    });

    it.each([
        { name: 'Vue', initial: mockSkills, action: 'create', method: 'post', expectedCall: { name: 'Vue', disabled: false } },
        { name: 'Node', initial: mockSkills, action: 'enable', method: 'put', expectedCall: { disabled: false } },
        { name: 'React', initial: mockSkills, action: 'disable', method: 'put', expectedCall: { disabled: true } }
    ])('toggleSkill should $action skill', async ({ name, initial, method, expectedCall }) => {
        const { result, queryClient } = await setupHook(initial);
        mockClient[method as 'post' | 'put'].mockResolvedValue({ data: 'success' });

        await act(async () => await result.current.toggleSkill(name));

        expect(mockClient[method as 'post' | 'put']).toHaveBeenCalledWith(`/skills/${name}`, expect.objectContaining(expectedCall));
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        const cached = cachedSkills(queryClient);
        expect(cached.items.find(s => s.name === name)).toMatchObject(expectedCall);
        if (method === 'post') {
            expect(cached.total).toBe(initial.length + 1);
            expect(cached.items.map(s => s.name)).toContain('React');
        }
    });

    it('removeSkill should hard delete the skill from the database', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.delete.mockResolvedValue({ data: 'success' });

        await act(async () => await result.current.removeSkill('React'));

        expect(mockClient.delete).toHaveBeenCalledWith('/skills/React');
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.map(s => s.name)).not.toContain('React');
        expect(cachedSkills(queryClient).total).toBe(mockSkills.length - 1);
    });

    it('isInLearnList should check visibility', async () => {
        const { result } = await setupHook();
        expect(result.current.isInLearnList('React')).toBe(true);
        expect(result.current.isInLearnList('Node')).toBe(false);
        expect(result.current.isInLearnList('Ghost')).toBe(false);
    });

    it('updates skill details via API', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.put.mockResolvedValue({ data: 'success' });

        await act(async () => await result.current.updateSkill('React', { description: 'Updated' }));

        expect(mockClient.put).toHaveBeenCalledWith('/skills/React', expect.objectContaining({ description: 'Updated' }));
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.find(s => s.name === 'React')?.description).toBe('Updated');
    });

    it('saveSkill creates new skill if not exists', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.post.mockResolvedValue({ data: 'success' });
        const newSkill = { name: 'NewSkill', description: 'New Description', learningPath: [] };

        await act(async () => await result.current.saveSkill(newSkill));

        expect(mockClient.post).toHaveBeenCalledWith('/skills/NewSkill', expect.objectContaining({ name: 'NewSkill', description: 'New Description' }));
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.find(s => s.name === 'NewSkill')?.description).toBe('New Description');
    });

    it('saveSkill updates existing skill', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.put.mockResolvedValue({ data: 'success' });

        await act(async () => await result.current.saveSkill({ name: 'React', description: 'Updated Description', learningPath: [] }));

        expect(mockClient.put).toHaveBeenCalledWith('/skills/React', expect.objectContaining({ description: 'Updated Description' }));
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.find(s => s.name === 'React')?.description).toBe('Updated Description');
    });

    it('updateSkills patches all selected skills in one request', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.post.mockResolvedValue({ data: { updated: 2 } });

        await act(async () => await result.current.updateSkills(['React', 'Node'], { verified: false }));

        expect(mockClient.post).toHaveBeenCalledWith('/skills/bulk', { names: ['React', 'Node'], updates: { verified: false } });
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.filter(s => s.verified === false)).toHaveLength(2);
    });

    it('removeSkills deletes all selected skills in one request', async () => {
        const { result, queryClient } = await setupHook();
        mockClient.post.mockResolvedValue({ data: { deleted: 2 } });

        await act(async () => await result.current.removeSkills(['React', 'Node']));

        expect(mockClient.post).toHaveBeenCalledWith('/skills/bulk/delete', { names: ['React', 'Node'] });
        expect(mockClient.get).toHaveBeenCalledTimes(1);
        expect(cachedSkills(queryClient).items.map(s => s.name)).toEqual(['EmptySkill']);
        expect(cachedSkills(queryClient).total).toBe(1);
    });
});
