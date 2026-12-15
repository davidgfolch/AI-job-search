import { useEffect, useMemo, useRef, useState } from 'react';
import type { Job } from '../../api/ViewerApi';
import { titleWithShortcut } from '../../shortcutsConfig';
import { useShortcuts } from '../../shortcutsContext';
import ShortcutBadge from '../ShortcutBadge';
import { duplicatedJobDate, duplicatedJobFlags, parseDuplicatedIds } from './duplicatedJobs';

interface JobDetailHeaderProps {
    job: Job;
    /** The duplicate chain of `job`, newest first: its duplicate, that job's duplicate, and so on. */
    duplicatedJobs?: Job[];
    /** `chain` is the duplicate path being opened, so the panel can show it in the duplicate history. */
    onOpenDuplicated?: (id: number, chain?: Job[]) => void;
    /** Shown as an X on the duplicated job, back to the normal list + detail view. */
    onClose?: () => void;
}

export default function JobDetailHeader({ job, duplicatedJobs = [], onOpenDuplicated, onClose }: JobDetailHeaderProps) {
    const { shortcuts, modifierPressed } = useShortcuts();
    // The picker is bound to the job it was opened on, so showing another job closes it without an effect.
    const [pickerState, setPickerState] = useState({ open: false, jobId: job.id });
    const pickerOpen = pickerState.open && pickerState.jobId === job.id;
    const pickerRef = useRef<HTMLDivElement>(null);
    const duplicatedIds = useMemo(() => parseDuplicatedIds(job.duplicated_id), [job.duplicated_id]);
    const setPickerOpen = (open: boolean) => setPickerState({ open, jobId: job.id });
    useEffect(() => {
        if (!pickerOpen) return;
        const closeOnOutsideClick = (event: MouseEvent) => {
            if (!pickerRef.current?.contains(event.target as Node)) setPickerState({ open: false, jobId: job.id });
        };
        document.addEventListener('mousedown', closeOnOutsideClick);
        return () => document.removeEventListener('mousedown', closeOnOutsideClick);
    }, [pickerOpen, job.id]);
    const openDuplicated = (id: number, chain: Job[]) => {
        setPickerOpen(false);
        onOpenDuplicated?.(id, chain);
    };
    return (
        <div className="job-detail-header">
            <h2 id="job-detail-title">
                <a href={job.url || '#'} target="_blank" rel="noopener noreferrer" className="job-link" title={titleWithShortcut('Open job URL', shortcuts.openUrl)}>
                    {job.title}
                    <ShortcutBadge display={shortcuts.openUrl.display} visible={modifierPressed} />
                </a>
            </h2>
            {onOpenDuplicated && duplicatedJobs.length > 1 && (
                <div className="duplicated-picker" ref={pickerRef} onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); setPickerOpen(false); } }}>
                    <button type="button" id="open-duplicated-btn" className="create-job-btn duplicated-btn duplicated-picker-toggle"
                        aria-haspopup="listbox" aria-expanded={pickerOpen} title="Open a duplicated job"
                        onClick={() => setPickerOpen(!pickerOpen)}>
                        Open Duplicated ({duplicatedJobs.length})
                    </button>
                    {pickerOpen && (
                        <div className="duplicated-picker-menu" role="listbox" aria-label="Open duplicated job">
                            {duplicatedJobs.map((duplicated, index) => (
                                <button key={duplicated.id} type="button" role="option" aria-selected={false} className="duplicated-picker-option"
                                    onClick={() => openDuplicated(duplicated.id, duplicatedJobs.slice(0, index + 1))}>
                                    {duplicatedJobFlags(duplicated).map(flag => (
                                        <span key={flag.key} className={`duplicated-flag-badge duplicated-flag-${flag.key}`}>{flag.label}</span>
                                    ))}
                                    <span className="duplicated-picker-date">{duplicatedJobDate(duplicated)}</span>
                                </button>
                            ))}
                        </div>
                    )}
                </div>
            )}
            {onOpenDuplicated && duplicatedJobs.length <= 1 && duplicatedIds.length === 1 && (
                <button id="open-duplicated-btn" className="create-job-btn duplicated-btn"
                    title={`Open duplicated job (${duplicatedIds[0]})`}
                    onClick={() => onOpenDuplicated(duplicatedJobs.length === 1 ? duplicatedJobs[0].id : duplicatedIds[0])}>
                    Open Duplicated
                </button>
            )}
            {onClose && (
                <button type="button" className="duplicated-close-btn" onClick={onClose}
                    aria-label="Close duplicated view" title="Close duplicated view">✕</button>
            )}
            <ShortcutBadge display={shortcuts.detailFocus.display} visible={modifierPressed} />
        </div>
    );
}
