import type { Job } from '../../api/ViewerApi';
import { BOOLEAN_FILTERS } from '../../constants';

/** `duplicated_id` is the single id of the version this job duplicates; the chain of duplicates is followed hop by hop. */
export function parseDuplicatedIds(duplicatedId: Job['duplicated_id']): number[] {
    if (!duplicatedId) return [];
    const ids = String(duplicatedId).split(',')
        .map(part => Number(part.trim()))
        .filter(id => Number.isInteger(id) && id > 0);
    return [...new Set(ids)];
}

/** Status flags set on the job, rendered as badges in the duplicate picker. */
export function duplicatedJobFlags(job: Job): { key: string; label: string }[] {
    return BOOLEAN_FILTERS
        .filter(({ key }) => key !== 'duplicated' && job[key as keyof Job] === true)
        .map(({ key, label }) => ({ key: String(key), label }));
}

/** Creation date shown next to the duplicate flags. */
export function duplicatedJobDate(job: Job): string {
    return job.created ? job.created.slice(0, 10) : 'unknown date';
}

/** Creation timestamp shown on the duplicate breadcrumb, in the same format as the job dates of the detail panel. */
export function duplicatedJobTimestamp(job: Job): string {
    if (!job.created) return 'unknown date';
    return new Date(job.created).toLocaleString(undefined, {
        year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit',
    });
}
