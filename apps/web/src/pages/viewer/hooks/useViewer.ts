import { useEffect, useMemo, useState, useRef } from 'react';
import { useJobsData } from './useJobsData';
import { useJobSelection } from './useJobSelection';
import { useJobMutations, type TabType } from './useJobMutations';
import { useAppliedModal } from './useAppliedModal';
import { useModalityValues } from '../../common/hooks/useModalityValues';
import { toggleJobSelection } from './selectionToggle';
import { type Job, type JobListParams, jobsApi } from '../api/ViewerApi';
import { STATE_FIELDS } from '../constants';

export type { TabType };

export const useViewer = () => {
    const [activeTab, setActiveTab] = useState<TabType>('list');
    const { data: modalityValues = [] } = useModalityValues();
    const {
        filters, setFilters, allJobs, setAllJobs, isLoadingMore, data, isLoading, isPlaceholderData, error: queryError, handleLoadMore, setIsLoadingMore, hardRefresh, reloadCurrentPage
    } = useJobsData();
    const apiError = data?.error; // Error returned from API (e.g., database errors)
    const [dismissedApiErrors, setDismissedApiErrors] = useState<Set<string>>(new Set());
    const [dismissedFilters, setDismissedFilters] = useState(filters);
    if (dismissedFilters !== filters) {
        setDismissedFilters(filters);
        setDismissedApiErrors(new Set());
    }
    const displayedApiError = apiError && !dismissedApiErrors.has(apiError) ? apiError : null;
    const hasMorePages = allJobs.length < (data?.total || 0);
    const shouldAutoSelectNextPage = useRef(false);
    const handleLoadMoreWithAutoSelect = () => {
        shouldAutoSelectNextPage.current = true;
        handleLoadMore();
    };
    const {
        selectedJob, setSelectedJob, selectedIds, setSelectedIds,
        selectionMode, setSelectionMode, handleJobSelect, navigateJob, autoSelectNext: autoSelectNextRef
    } = useJobSelection({ allJobs, filters, setFilters, onLoadMore: handleLoadMoreWithAutoSelect, hasMorePages });
    const [activeConfigName, setActiveConfigName] = useState<string>('');

    const handleJobSelectRef = useRef(handleJobSelect);
    useEffect(() => {
        handleJobSelectRef.current = handleJobSelect;
    }, [handleJobSelect]);

    const {
        message, setMessage, confirmModal, handleJobUpdate, ignoreSelected, deleteSelected, deleteSingleJob, createMutation, bulkUpdateMutation
    } = useJobMutations({
        filters, allJobs, selectedJob, setSelectedJob, activeTab, autoSelectNext: autoSelectNextRef,
        selectedIds, setSelectedIds, selectionMode, setSelectionMode,
        onJobUpdated: (updatedJob) => {
            setAllJobs(jobs => {
                if ((filters.ignored !== updatedJob.ignored) || 
                    (filters.seen !== updatedJob.seen) || 
                    (filters.applied !== updatedJob.applied) || 
                    (filters.discarded !== updatedJob.discarded) ||
                    (filters.closed !== updatedJob.closed)) {
                    return jobs.filter(j => j.id !== updatedJob.id);
                }
                return jobs.map(j => j.id === updatedJob.id ? updatedJob : j);
            });
        },
        onJobsDeleted: (ids) => {
            if (ids === 'all') {
                setAllJobs([]);
                setFilters(f => ({ ...f, page: 1 }));
            } else {
                setAllJobs(jobs => jobs.filter(j => !ids.includes(j.id)));
            }
        },
        activeConfigName,
    });

    const handleDismissMessage = () => {
        setMessage(null);
        if (displayedApiError) {
            setDismissedApiErrors(prev => new Set(prev).add(displayedApiError));
        }
    };

    const { isModalOpen: isAppliedModalOpen, openModal: openAppliedModal, handleConfirm: handleAppliedConfirm, handleCancel: handleAppliedCancel } = useAppliedModal({
        selectedJob, allJobs, onJobUpdate: handleJobUpdate,
        onBulkUpdate: (ids: number[], update: Partial<Job>) => {
            // Set autoSelectNext for single job updates (e.g., from modal with selectedIds.size === 1)
            if (ids.length === 1 && activeTab === 'list') {
                const hasStateChange = STATE_FIELDS.some((field) => field in update);
                if (hasStateChange) {
                    const index = allJobs.findIndex(j => j.id === ids[0]);
                    autoSelectNextRef.current = {
                        shouldSelect: true,
                        previousJobId: ids[0],
                        previousJobIndex: index !== -1 ? index : undefined
                    };
                }
            }
            bulkUpdateMutation.mutate({ ids, update });
        },
        selectedIds, selectionMode,
    });

    const shouldSelectFirstRef = useRef(false);
    const [selectFirstTick, setSelectFirstTick] = useState(0);
    const armSelectFirst = () => {
        shouldSelectFirstRef.current = true;
        setSelectFirstTick(tick => tick + 1);
    };
    const [creationSessionId, setCreationSessionId] = useState(0);
    // Every duplicate opened from the right panel is pushed here, so the panel can show the chain it came from.
    const [duplicatedHistory, setDuplicatedHistory] = useState<Job[]>([]);
    const duplicatedJob = duplicatedHistory.length ? duplicatedHistory[duplicatedHistory.length - 1] : null;
    // The left panel can follow the same trail, so any two versions are compared side by side. The version
    // is bound to the selected job, which keeps a job picked for a previous selection from showing up again.
    const [leftVersion, setLeftVersion] = useState<{ originId: number; job: Job } | null>(null);
    const leftJob = duplicatedHistory.length && leftVersion && leftVersion.originId === selectedJob?.id ? leftVersion.job : null;
    const selectLeftVersion = (selected: Job | null) => {
        if (!selectedJob) return;
        setLeftVersion(selected ? { originId: selectedJob.id, job: selected } : null);
    };
    const autoSelectAllAfterLoad = useRef(false);
    // Loading a filter configuration replaces the list, so the previously selected job usually stops being a row.
    // It is skipped for `auto_select_all` configurations, which take over the whole selection.
    const selectFirstAfterConfigLoad = useRef(false);
    const handleConfigLoad = (loadedFilters: JobListParams) => {
        selectFirstAfterConfigLoad.current = loadedFilters.auto_select_all !== true;
    };

    const openDuplicatedJob = async (id: number, chain?: Job[]) => {
        try {
            setLeftVersion(null);
            // A chain already carries every hop, so the history shows the path that was skipped over.
            if (chain?.length) { setDuplicatedHistory(history => [...history, ...chain]); return; }
            const duplicated = await jobsApi.getJob(id);
            setDuplicatedHistory(history => [...history, duplicated]);
        } catch (e) { console.error("Failed to load duplicated job", e); }
    };

    const configKey = useMemo(() =>
        // `auto_select_all` and `filter_expanded` are configuration behaviour, not job filters: excluding them
        // keeps toggling the pills from clearing the list, and the dedicated effect below arms the auto-selection.
        JSON.stringify(Object.fromEntries(Object.entries(filters).filter(([key]) => key !== 'page' && key !== 'auto_select_all' && key !== 'filter_expanded'))),
    [filters]);

    useEffect(() => {
        setAllJobs([]);
    }, [configKey, setAllJobs]);

    useEffect(() => {
        if (data?.items && data.page === (filters.page || 1) && !isPlaceholderData) {
            setAllJobs(jobs => {
                if (filters.page === 1) return data.items;
                const newItems = data.items.filter(item => !jobs.some(p => p.id === item.id));
                if (newItems.length === 0) return jobs;
                if (shouldAutoSelectNextPage.current) {
                    setTimeout(() => { handleJobSelectRef.current(newItems[0]); shouldAutoSelectNextPage.current = false; }, 0);
                }
                return [...jobs, ...newItems];
            });
            setIsLoadingMore(false);
        }
    }, [data, filters.page, isPlaceholderData, setAllJobs, setIsLoadingMore]);

    // Arm the auto-selection whenever a filter set with `auto_select_all` is applied (config load, pill toggle or
    // a filter change). It is disarmed once the selection is applied, so manually deselecting rows is respected
    // until the next configuration/filter change.
    useEffect(() => {
        autoSelectAllAfterLoad.current = filters.auto_select_all === true;
    }, [filters.auto_select_all, configKey]);

    useEffect(() => {
        if (!autoSelectAllAfterLoad.current || isPlaceholderData) return;
        if ((filters.page || 1) !== 1 || data?.page !== 1 || !data.items?.length) return;
        autoSelectAllAfterLoad.current = false;
        if (selectionMode !== 'all') setSelectionMode('all');
    }, [data, filters.page, filters.auto_select_all, isPlaceholderData, configKey, selectionMode, setSelectionMode]);

    // A configuration load only keeps the current selection when the selected job is still a row in the new list;
    // otherwise the first job is selected so the detail panel never shows a job outside the filtered list.
    useEffect(() => {
        if (!selectFirstAfterConfigLoad.current || isPlaceholderData) return;
        if ((filters.page || 1) !== 1 || data?.page !== 1) return;
        selectFirstAfterConfigLoad.current = false;
        const items = data.items || [];
        if (!items.length) return;
        if (!selectedJob || !items.some(job => job.id === selectedJob.id)) {
            handleJobSelectRef.current(items[0]);
        }
    }, [data, filters.page, isPlaceholderData, selectedJob]);

    useEffect(() => {
        if (shouldSelectFirstRef.current && data?.items?.length) {
            shouldSelectFirstRef.current = false;
            handleJobSelectRef.current(data.items[0]);
        }
    }, [selectFirstTick, data]);

    const selectedIndex = allJobs.findIndex(j => j.id === selectedJob?.id) ?? -1;
    const hasNext = (selectedIndex >= 0 && selectedIndex < allJobs.length - 1) || hasMorePages;
    const hasPrevious = selectedIndex > 0;

    return {
        state: { filters, allJobs, selectedJob, activeTab, message, data, selectedIds, selectionMode, confirmModal, activeConfigName, creationSessionId, duplicatedJob, duplicatedHistory, leftJob, modalityValues,
            appliedModal: { isOpen: isAppliedModalOpen, onConfirm: handleAppliedConfirm, onCancel: handleAppliedCancel } },
        status: { isLoading: (isLoading || isPlaceholderData) && (filters.page || 1) === 1, isLoadingMore, error: queryError, apiError: displayedApiError, hasNext, hasPrevious },
        actions: {
            setFilters, setActiveTab, setMessage, selectJob: handleJobSelect, updateJob: handleJobUpdate,
            ignoreJob: () => handleJobUpdate({ ignored: true }), seenJob: () => handleJobUpdate({ seen: true }),
            appliedJob: openAppliedModal, discardedJob: () => handleJobUpdate({ discarded: true }), closedJob: () => handleJobUpdate({ closed: true }),
            deleteJob: deleteSingleJob, nextJob: () => navigateJob('next'), previousJob: () => navigateJob('previous'), loadMore: handleLoadMore,
            toggleSelectJob: (id: number) => toggleJobSelection({ id, selectionMode, selectedIds, allJobs, setSelectionMode, setSelectedIds, setSelectedJob }),
            toggleSelectAll: () => selectionMode === 'all' ? (setSelectionMode('none'), setSelectedIds(new Set())) : setSelectionMode('all'),
            ignoreSelected, deleteSelected, setActiveConfigName, onConfigLoad: handleConfigLoad, closeConfirmModal: () => confirmModal.close(), dismissMessage: handleDismissMessage,
            createJob: async (data: Partial<Job>) => {
                await createMutation.mutateAsync(data);
                setActiveTab('list'); setFilters(f => ({ ...f, page: 1 })); setCreationSessionId(p => p + 1);
            },
            refreshJobs: async () => filters.page !== 1 ? (armSelectFirst(), setFilters(f => ({ ...f, page: 1 }))) : (armSelectFirst(), await hardRefresh()),
            // Re-applying the filter configuration that is already active leaves the query key untouched, so the
            // list would keep the jobs it already has. Refetch the page in place instead, keeping the selection.
            reloadJobList: reloadCurrentPage,
            openDuplicatedJob, selectLeftVersion,
            closeDuplicatedJob: () => { setDuplicatedHistory([]); setLeftVersion(null); },
            // Walking back drops the hops after `index`; a left version that is no longer in the trail is dropped too.
            selectDuplicatedHistory: (index: number) => {
                const kept = duplicatedHistory.slice(0, index + 1);
                setDuplicatedHistory(kept);
                setLeftVersion(version => version && kept.some(job => job.id === version.job.id) ? version : null);
            },
            closeSelectedJob: () => { setSelectedJob(null); setSelectionMode('none'); setSelectedIds(new Set()); },
        },
    };
};
