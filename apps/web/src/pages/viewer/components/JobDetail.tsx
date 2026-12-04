import { useState, useRef, useEffect, useMemo, useCallback, type ReactNode, type RefObject } from 'react';
import { useQuery } from '@tanstack/react-query';
import ReactMarkdownCustom from '../../common/components/core/ReactMarkdownCustom';
import { jobsApi, type Job } from "../api/ViewerApi";
import './JobDetail.css';
import './Filters.css';
import './FilterConfigurations.css';
import SalaryCalculator from './salaryCalculator/SalaryCalculator';
import { parseSalaryCalculationFromComments, parseAllSalaryCalculationsFromComments } from './salaryCalculator/salaryFormatters';
import { STATE_FIELDS } from '../constants';
import JobDetailHeader from './job-detail/JobDetailHeader';
import JobDetailInfo from './job-detail/JobDetailInfo';
import JobDetailCompactHeader from './job-detail/JobDetailCompactHeader';
import { parseDuplicatedIds } from './job-detail/duplicatedJobs';
import type { AppliedCompanyJob } from '../api/ViewerApi';

interface JobDetailProps {
    job: Job;
    onUpdate?: (data: Partial<Job>) => void;
    onOpenDuplicated?: (id: number) => void;
    /** X button of the duplicated job, closing the side-by-side comparison. */
    onClose?: () => void;
    /** Rendered right below the header, used for the duplicate history breadcrumb. */
    headerExtra?: ReactNode;
    hideDuplicatedButton?: boolean;
    detailScrollRef?: RefObject<HTMLDivElement | null>;
}

    export default function JobDetail({ job, onUpdate, onOpenDuplicated, onClose, headerExtra, hideDuplicatedButton, detailScrollRef }: JobDetailProps) {
    const { data: appliedCompanyJobs, isLoading: loadingApplied } = useQuery<AppliedCompanyJob[]>({
        queryKey: ['appliedCompanyJobs', job.company, job.client],
        queryFn: async () => {
            if (!job.company) return [];
            const jobs = await jobsApi.getAppliedJobsByCompany(job.company, job.client || undefined);
            if (jobs.length > 60) { jobs.splice(60); jobs[60 - 1].created = '...'; }
            return jobs;
        },
        enabled: !!job.company,
        staleTime: 5 * 60 * 1000,
    });

    // `duplicated_id` links a job to the version it duplicates, so following it yields the chain the selector offers.
    const duplicatedId = useMemo(() => parseDuplicatedIds(job.duplicated_id)[0], [job.duplicated_id]);
    const { data: duplicatedJobs = [] } = useQuery<Job[]>({
        queryKey: ['duplicatedChain', job.id, duplicatedId],
        queryFn: async () => {
            const chain: Job[] = [];
            const seen = new Set([job.id]);
            let nextId: number | undefined = duplicatedId;
            while (nextId && !seen.has(nextId) && chain.length < 10) {
                seen.add(nextId);
                const duplicated = await jobsApi.getJob(nextId);
                chain.push(duplicated);
                nextId = parseDuplicatedIds(duplicated.duplicated_id)[0];
            }
            return chain;
        },
        enabled: !!duplicatedId,
        staleTime: 5 * 60 * 1000,
    });

    const contentRef = useRef<HTMLDivElement>(null);
    const setContentRef = useCallback((node: HTMLDivElement | null) => {
        contentRef.current = node;
        if (detailScrollRef) detailScrollRef.current = node;
    }, [detailScrollRef]);
    const savedCalcParams = useMemo(() => parseSalaryCalculationFromComments(job.comments), [job.comments]);
    const allSavedCalcParams = useMemo(() => parseAllSalaryCalculationsFromComments(job.comments), [job.comments]);
    const [showCalculator, setShowCalculator] = useState(!!savedCalcParams);
    const [calcSource, setCalcSource] = useState({ id: job.id, params: savedCalcParams });
    if (calcSource.id !== job.id || calcSource.params !== savedCalcParams) {
        setCalcSource({ id: job.id, params: savedCalcParams });
        setShowCalculator(!!savedCalcParams);
    }
    const [isScrolled, setIsScrolled] = useState(false);
    const [commentsCollapsed, setCommentsCollapsed] = useState(false);

    const handleScroll = useCallback(() => {
        if (contentRef.current) setIsScrolled(contentRef.current.scrollTop > 50);
    }, []);

    useEffect(() => { if (contentRef.current) contentRef.current.scrollTop = 0; }, [job]);

    useEffect(() => { contentRef.current?.focus({ preventScroll: true }); }, [job.id]);

    useEffect(() => {
        const content = contentRef.current;
        if (content) { content.addEventListener('scroll', handleScroll); return () => content.removeEventListener('scroll', handleScroll); }
    }, [handleScroll]);

    return (
        <div className="job-detail">
            <JobDetailHeader job={job} duplicatedJobs={duplicatedJobs} onOpenDuplicated={hideDuplicatedButton ? undefined : onOpenDuplicated} onClose={onClose} />
            {headerExtra}
            <div className="job-detail-scroll-wrapper">
                <div className="job-status-floating">
                    {STATE_FIELDS.filter(field => job[field as keyof Job] === true).map(status => (
                        <span key={status} className={`status-tag status-${status}`}>{status.replace(/_/g, ' ')}</span>
                    ))}
                </div>
                <div className="job-detail-content" ref={setContentRef} tabIndex={-1}>
                    {isScrolled && <JobDetailCompactHeader job={job} />}
                    <JobDetailInfo job={job} appliedCompanyJobs={appliedCompanyJobs || []} loadingApplied={loadingApplied} onUpdate={onUpdate} onToggleCalculator={() => setShowCalculator(!showCalculator)} />
                    {showCalculator && <SalaryCalculator key={job.id} onClose={() => setShowCalculator(false)} job={job} onUpdate={onUpdate} initialParams={savedCalcParams} allSavedParams={allSavedCalcParams} />}
                    {job.comments && (
                        <div className="job-comments">
                            <h3 onClick={() => setCommentsCollapsed(!commentsCollapsed)} style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                Comments
                                <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>
                                    {commentsCollapsed ? '▶' : '▼'}
                                </span>
                            </h3>
                            {!commentsCollapsed && (
                                <div className="markdown-content"><ReactMarkdownCustom breaks>{job.comments}</ReactMarkdownCustom></div>
                            )}
                        </div>
                    )}
                    {job.markdown && (
                        <div className="job-markdown"><div className="markdown-content"><ReactMarkdownCustom>{job.markdown}</ReactMarkdownCustom></div></div>
                    )}
                </div>
            </div>
        </div>
    );
}
