import { useRef } from 'react';
import type { Job, JobListParams } from '../api/ViewerApi';
import './JobTable.css';
import { getJobStatusBadges } from './statusBadges';
import { useAutoLoadMore } from '../hooks/useAutoLoadMore';
import { useScrollSelectedIntoView } from '../hooks/useScrollSelectedIntoView';
import { calculateLapsedTime, calculateLapsedTimeDetail } from '../../common/utils/dateUtils';
import HoverTooltip from '../../common/components/core/HoverTooltip';

interface JobTableProps {
    jobs: Job[];
    selectedJob: Job | null;
    onJobSelect: (job: Job) => void;
    onLoadMore?: () => void;
    hasMore?: boolean;
    isLoadingMore?: boolean;
    selectedIds: Set<number>;
    selectionMode: 'none' | 'manual' | 'all';
    onToggleSelectJob: (id: number) => void;
    onToggleSelectAll: () => void;
    containerRef: React.RefObject<HTMLDivElement | null>;
    filters?: JobListParams;
}

export default function JobTable({ 
    jobs, 
    selectedJob, 
    onJobSelect, 
    onLoadMore, 
    hasMore,
    isLoadingMore,
    selectedIds,
    selectionMode,
    onToggleSelectJob,
    onToggleSelectAll,
    containerRef,
    filters,
}: JobTableProps) {
    const sentinelRef = useRef<HTMLDivElement>(null);
    const contentRef = useRef<HTMLTableElement>(null);

    useAutoLoadMore({
        contentRef,
        sentinelRef,
        itemCount: jobs.length,
        hasMore,
        isLoading: isLoadingMore,
        onLoadMore,
    });

    const selectedRowRef = useRef<HTMLTableRowElement>(null);

    useScrollSelectedIntoView({ containerRef, rowRef: selectedRowRef, selectedId: selectedJob?.id });

    // The status column never expands, so it is sized to the busiest visible row:
    // 20px per badge, 4px gaps and 16px cell padding. 276px covers the 11 possible badges.
    const badgeCount = (job: Job) => (job.comments ? 1 : 0) + getJobStatusBadges(job, filters).length;
    const widestBadgeRow = jobs.reduce((max, job) => Math.max(max, badgeCount(job)), 0);
    const statusWidth = Math.min(widestBadgeRow * 24 + 12, 276);
    const tableStyle = { '--status-col-width': `${statusWidth}px` } as React.CSSProperties;

    return (
        <div className="job-table-container" ref={containerRef} tabIndex={-1}>
            <table id="job-table" className="job-table" ref={contentRef} style={tableStyle}>
                <thead>
                    <tr>
                        <th className="checkbox-column">
                            <input 
                                id="job-table-select-all"
                                name="select_all"
                                type="checkbox" 
                                checked={selectionMode === 'all'}
                                onChange={onToggleSelectAll}
                                title="Select All"
                            />
                        </th>
                        <th className="salary-column text-no-wrap">Salary</th>
                        <th className="title-column text-no-wrap">Title</th>
                        <th className="company-column text-no-wrap">Company</th>
                        <th id="job-table-location-header" className="location-column text-no-wrap">Location</th>
                        <th id="job-table-modality-header" className="modality-column text-no-wrap">Modality</th>
                        <th className="status-column text-no-wrap">Status</th>
                        <th className="created-column text-no-wrap">Created</th>
                    </tr>
                </thead>
                <tbody>
                    {jobs.map((job) => {
                        const isSelected = selectedJob?.id === job.id;
                        return (
                            <tr
                                id={`job-row-${job.id}`}
                                key={job.id}
                                ref={isSelected ? selectedRowRef : undefined}
                                className={isSelected ? 'selected' : ''}
                                onClick={() => onJobSelect(job)}>
                            <td className="checkbox-column" onClick={(e) => e.stopPropagation()}>
                                <input 
                                    id={`job-table-select-${job.id}`}
                                    name={`select_job_${job.id}`}
                                    type="checkbox" 
                                    checked={selectionMode === 'all' || selectedIds.has(job.id)}
                                    onChange={() => onToggleSelectJob(job.id)}
                                    onClick={(e) => e.stopPropagation()}
                                />
                            </td>
                            <td className="salary-column text-no-wrap">{job.salary || '-'}</td>
                            <td className="title-column text-no-wrap">{job.title || '-'}</td>
                            <td className="company-column text-no-wrap">{job.company || '-'}</td>
                            <td id={`job-location-${job.id}`} className="location-column text-no-wrap" title={job.location || undefined}>{job.location || '-'}</td>
                            <td id={`job-modality-${job.id}`} className="modality-column text-no-wrap">
                                <div className="modality-badges">
                                    {job.modality?.length ? job.modality.map(value => (
                                        <span key={value} className="modality-badge" title={value}>{value.charAt(0).toUpperCase()}</span>
                                    )) : '-'}
                                </div>
                            </td>
                            <td className="status-column text-no-wrap">
                                <div className="status-badges">
                                    {job.comments && (
                                        <HoverTooltip content={job.comments} placement="top" showDelay={150} preserveWhitespace>
                                            <span className="status-badge status-comments">📝</span>
                                        </HoverTooltip>
                                    )}
                                    {getJobStatusBadges(job, filters).map(badge => (
                                        <span
                                            key={badge.key}
                                            className={`status-badge status-${badge.key}`}
                                            title={badge.title}>
                                            {badge.text}
                                        </span>
                                    ))}
                                </div>
                            </td>
                            <td className="created-column text-no-wrap" title={calculateLapsedTimeDetail(job.created)}>{calculateLapsedTime(job.created)}</td>
                        </tr>
                        );
                    })}
                </tbody>
            </table>
            {/* Stable bottom-of-list marker. It must not be a table row: a row that gets replaced when a
                page is appended would leave the IntersectionObserver watching a mid-list element. */}
            <div ref={sentinelRef} className="job-table-sentinel" aria-hidden="true" />
        </div>
    );
}
