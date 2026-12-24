import { renderHook, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { useJobMutations, getDeleteOldJobsMsg } from '../useJobMutations';
import { createWrapper, createDefaultJobMutationsProps } from '../../../test/ViewerTestUtils';
import { createMockJob } from '../../test/test-utils';

vi.mock('../../api/ViewerApi', () => ({
    jobsApi: { updateJob: vi.fn(), bulkUpdateJobs: vi.fn(), deleteJobs: vi.fn(), createJob: vi.fn() },
}));

const mocks = vi.hoisted(() => ({
    bulkUpdateMutation: { mutate: vi.fn() },
    bulkDeleteMutation: { mutate: vi.fn() },
}));
vi.mock('../useBulkJobMutations', () => ({
    useBulkJobMutations: () => mocks
}));

describe('useJobMutations - delete paths and modal shim', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    const propsWith = (overrides: Partial<Parameters<typeof useJobMutations>[0]> = {}) => ({
        ...createDefaultJobMutationsProps(),
        ...overrides,
    });

    it('uses the special confirmation message for the clean-up configuration', () => {
        const { result } = renderHook(() => useJobMutations(propsWith({ activeConfigName: 'Clean - Delete old jobs' })), { wrapper: createWrapper() });
        act(() => result.current.deleteSelected(7));
        expect(result.current.confirmModal.message).toBe(getDeleteOldJobsMsg(7));
    });

    it('deletes a single job and arms auto-selection of the next one', () => {
        const job = createMockJob({ id: 42, title: 'Senior Dev' });
        const props = propsWith({ selectedJob: job, allJobs: [job] });
        const { result } = renderHook(() => useJobMutations(props), { wrapper: createWrapper() });

        act(() => result.current.deleteSingleJob());
        expect(result.current.confirmModal.message).toBe('Are you sure you want to delete "Senior Dev"?');
        act(() => result.current.confirmModal.onConfirm());
        expect(props.autoSelectNext.current).toEqual({ shouldSelect: true, previousJobId: 42, previousJobIndex: 0 });
        expect(mocks.bulkDeleteMutation.mutate).toHaveBeenCalledWith({ ids: [42] });
    });

    it('ignores the fallback title when deleting a job without title', () => {
        const job = createMockJob({ id: 7, title: undefined });
        const { result } = renderHook(() => useJobMutations(propsWith({ selectedJob: job })), { wrapper: createWrapper() });
        act(() => result.current.deleteSingleJob());
        expect(result.current.confirmModal.message).toBe('Are you sure you want to delete "this job"?');
    });

    it('closes the confirmation modal through the backward-compatible shim', () => {
        const { result } = renderHook(() => useJobMutations(propsWith()), { wrapper: createWrapper() });
        act(() => result.current.deleteSelected(1));
        expect(result.current.confirmModal.isOpen).toBe(true);

        act(() => result.current.setConfirmModal(() => ({ isOpen: false })));
        expect(result.current.confirmModal.isOpen).toBe(false);

        act(() => result.current.deleteSelected(1));
        act(() => result.current.setConfirmModal({ isOpen: false }));
        expect(result.current.confirmModal.isOpen).toBe(false);
    });
});
