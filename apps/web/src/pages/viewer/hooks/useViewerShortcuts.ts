import { useCallback } from 'react';
import type { RefObject } from 'react';
import type { Job } from '../api/ViewerApi';
import type { ShortcutAction } from '../shortcutsConfig';
import type { TabType } from './useJobMutations';

export interface ViewerShortcutActions {
    ignoreJob: () => void;
    ignoreSelected: () => void;
    appliedJob: () => void;
    nextJob: () => void;
    previousJob: () => void;
    setActiveTab: (tab: TabType) => void;
}

export const useViewerShortcuts = (actions: ViewerShortcutActions, selectedJob: Job | null, isBulk: boolean, jobListRef: RefObject<HTMLDivElement | null>, detailScrollRef: RefObject<HTMLDivElement | null>, activeTab: TabType) => {
    return useCallback((action: ShortcutAction) => {
        const focusList = () => jobListRef.current?.focus({ preventScroll: true });
        switch (action) {
            case 'ignore': if (isBulk) actions.ignoreSelected(); else actions.ignoreJob(); break;
            case 'apply': actions.appliedJob(); break;
            case 'next': actions.nextJob(); break;
            case 'previous': actions.previousJob(); break;
            case 'openUrl': if (selectedJob?.url) window.open(selectedJob.url, '_blank'); break;
            case 'edit': actions.setActiveTab('edit'); break;
            // The list is mounted but hidden on another tab, so switch first and focus once it is rendered.
            case 'listFocus': if (activeTab !== 'list') { actions.setActiveTab('list'); requestAnimationFrame(focusList); } else focusList(); break;
            case 'detailFocus': detailScrollRef.current?.focus({ preventScroll: true }); break;
        }
    }, [actions, selectedJob, isBulk, jobListRef, detailScrollRef, activeTab]);
};
