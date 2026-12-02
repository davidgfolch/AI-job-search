import type { Job } from '../../api/ViewerApi';
import { duplicatedJobTimestamp } from './duplicatedJobs';

interface DuplicateBreadcrumbProps {
    /** Job shown in the left panel, where the duplicate chain started. */
    origin: Job;
    /** Duplicated jobs opened from it, oldest first. The last one is the default current hop. */
    history: Job[];
    /** Job the panel shows: its crumb is plain text rather than a link. Defaults to the last hop. */
    currentId?: number;
    onSelect?: (index: number) => void;
    /** Back to the origin: the right panel closes the duplicate view, the left one shows the origin again. */
    onOrigin: () => void;
}

const crumbTitle = (job: Job) => `#${job.id}${job.title ? ` ${job.title}` : ''}`;

export default function DuplicateBreadcrumb({ origin, history, currentId, onSelect, onOrigin }: DuplicateBreadcrumbProps) {
    const current = currentId ?? history[history.length - 1]?.id;
    return (
        <nav className="duplicate-breadcrumb" aria-label="Duplicate history">
            <span className="duplicate-breadcrumb-label">Duplicated jobs</span>
            {origin.id === current ? (
                <span className="duplicate-breadcrumb-current" title={crumbTitle(origin)}>{duplicatedJobTimestamp(origin)}</span>
            ) : (
                <button type="button" className="duplicate-breadcrumb-link" onClick={onOrigin} title={`Back to ${crumbTitle(origin)}`}>
                    {duplicatedJobTimestamp(origin)}
                </button>
            )}
            {history.map((job, index) => (
                <span key={`${job.id}-${index}`} className="duplicate-breadcrumb-item">
                    <span className="duplicate-breadcrumb-separator" aria-hidden="true">›</span>
                    {job.id === current ? (
                        <span className="duplicate-breadcrumb-current" title={crumbTitle(job)}>{duplicatedJobTimestamp(job)}</span>
                    ) : (
                        <button type="button" className="duplicate-breadcrumb-link" onClick={() => onSelect?.(index)} title={`Back to ${crumbTitle(job)}`}>
                            {duplicatedJobTimestamp(job)}
                        </button>
                    )}
                </span>
            ))}
        </nav>
    );
}
