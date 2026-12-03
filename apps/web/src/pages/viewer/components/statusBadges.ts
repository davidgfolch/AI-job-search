import type { Job, JobListParams } from '../api/ViewerApi';
import { BOOLEAN_FILTERS } from '../constants';

/**
 * Icons for the status flags, shared by the job list badges and the filter pills.
 * Flags without an entry keep their text label.
 */
export const STATUS_ICONS: Partial<Record<string, string>> = {
    flagged: '🚩',
    like: '❤️',
    ignored: '🚫',
    seen: '👁️',
    applied: '✅',
    discarded: '❌',
    closed: '🔒',
    ai_enriched: '🤖',
    easy_apply: '⚡',
    duplicated: '👥',
    comments: '📝',
};

/** Interview pipeline stages, collapsed into a single badge showing how many are set. */
export const INTERVIEW_STATUS_FIELDS = [
    'interview_rh',
    'interview',
    'interview_tech',
    'interview_technical_test',
    'interview_technical_test_done',
];

/** Status flags before the interview group in the status column */
const LEADING_STATUS_FIELDS = ['flagged', 'like', 'ignored', 'seen', 'applied', 'discarded', 'closed'];

/** Status flags after the interview group in the status column */
const TRAILING_STATUS_FIELDS = ['ai_enriched', 'easy_apply'];

export interface StatusBadge {
    key: string;
    text: string;
    title: string;
}

const labelFor = (key: string) => BOOLEAN_FILTERS.find(filter => filter.key === key)?.label ?? key.replace(/_/g, ' ');

const iconFor = (key: string) => STATUS_ICONS[key] ?? key.charAt(0).toUpperCase();

const isSet = (job: Job, key: string) => (job as unknown as Record<string, boolean | null>)[key] === true;

/**
 * A flag constrained by an include/exclude filter is true (or false) on every listed row,
 * so its badge repeats the filter instead of telling anything about the job.
 */
const isFiltered = (filters: Partial<JobListParams>, key: string) => {
    const value = (filters as unknown as Record<string, unknown>)[key];
    return value === true || value === false;
};

/**
 * Badges for the status column of a job row: one icon per active flag, with every
 * interview stage collapsed into a single badge that carries their count. Flags that the
 * current filters already constrain are left out.
 */
export function getJobStatusBadges(job: Job, filters: Partial<JobListParams> = {}): StatusBadge[] {
    const flagBadges = (keys: string[]) => keys
        .filter(key => !isFiltered(filters, key) && isSet(job, key))
        .map(key => ({ key, text: iconFor(key), title: labelFor(key) }));
    const interviewStages = INTERVIEW_STATUS_FIELDS.filter(key => !isFiltered(filters, key) && isSet(job, key));
    const interviewBadges = interviewStages.length ? [{
        key: 'interview',
        text: String(interviewStages.length),
        title: `Interviews: ${interviewStages.map(labelFor).join(', ')}`,
    }] : [];
    return [
        ...flagBadges(LEADING_STATUS_FIELDS),
        ...interviewBadges,
        ...flagBadges(TRAILING_STATUS_FIELDS),
    ];
}
