import { useEffect, type RefObject } from 'react';
import type { Job } from '../api/ViewerApi';
import JobDetail from './JobDetail';
import DuplicateBreadcrumb from './job-detail/DuplicateBreadcrumb';

interface JobDetailPanelsProps {
    mobileHidden?: boolean;
    selectedJob: Job | null;
    duplicatedJob: Job | null;
    /** Version picked in the left panel's breadcrumb; null shows the selected job. */
    leftJob?: Job | null;
    /** Duplicates opened so far, oldest first. */
    duplicatedHistory?: Job[];
    collapsedPanel: 'none' | 'left' | 'right';
    detailScrollRef?: RefObject<HTMLDivElement | null>;
    onUpdate: (data: Partial<Job>) => void;
    onOpenDuplicated: (id: number, chain?: Job[]) => void;
    onCloseDuplicated: () => void;
    onSelectDuplicated?: (index: number) => void;
    /** Moves the left panel through the same duplicate trail, so any two versions can be compared. */
    onSelectLeftVersion?: (job: Job | null) => void;
}

export default function JobDetailPanels({
    mobileHidden, selectedJob, duplicatedJob, leftJob, duplicatedHistory, collapsedPanel, detailScrollRef,
    onUpdate, onOpenDuplicated, onCloseDuplicated, onSelectDuplicated, onSelectLeftVersion,
}: JobDetailPanelsProps) {
    const shownJob = leftJob ?? selectedJob;
    const history = duplicatedJob ? duplicatedHistory ?? [duplicatedJob] : [];
    useEffect(() => {
        if (!duplicatedJob) return;
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key !== 'Escape' || event.defaultPrevented) return;
            if (document.querySelector('.modal-overlay')) return;
            const target = event.target;
            if (target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))) return;
            onCloseDuplicated();
        };
        window.addEventListener('keydown', onKeyDown);
        return () => window.removeEventListener('keydown', onKeyDown);
    }, [duplicatedJob, onCloseDuplicated]);
    return (
        <div id="viewer-right" className={`viewer-right ${!selectedJob || mobileHidden ? 'mobile-hidden' : ''}`}
            style={duplicatedJob ? { display: 'flex', gap: '1rem', flexDirection: 'row' } : collapsedPanel === 'right' ? { display: 'none' } : undefined}>
            {selectedJob && shownJob ? (
                <>
                    <div style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                        <JobDetail
                            key={shownJob.id}
                            job={shownJob}
                            onUpdate={onUpdate}
                            onOpenDuplicated={onOpenDuplicated}
                            hideDuplicatedButton={!!duplicatedJob}
                            detailScrollRef={detailScrollRef}
                            headerExtra={duplicatedJob ? (
                                <DuplicateBreadcrumb origin={selectedJob} history={history} currentId={shownJob.id}
                                    onSelect={index => onSelectLeftVersion?.(history[index])}
                                    onOrigin={() => onSelectLeftVersion?.(null)} />
                            ) : null} />
                    </div>
                    {duplicatedJob && (
                        <div id="duplicated-panel" style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column', borderLeft: '1px solid var(--border-color)', paddingLeft: '1rem' }}>
                            <JobDetail
                                key={duplicatedJob.id}
                                job={duplicatedJob}
                                onUpdate={onUpdate} // Allows updating the duplicated job too
                                onOpenDuplicated={onOpenDuplicated} // The duplicated job may have its own duplicate
                                onClose={onCloseDuplicated}
                                headerExtra={<DuplicateBreadcrumb origin={selectedJob} history={history}
                                    onSelect={onSelectDuplicated} onOrigin={onCloseDuplicated} />}
                            />
                        </div>
                    )}
                </>
            ) : (
                <div className="no-selection">
                    Select a job to view details
                </div>
            )}
        </div>
    );
}