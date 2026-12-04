import { describe, it, expect } from 'vitest';
import { getJobStatusBadges } from '../statusBadges';
import { createMockJob } from '../../test/test-utils';
import type { JobListParams } from '../../api/ViewerApi';

describe('getJobStatusBadges', () => {
    it('returns no badges when no flag is set', () => {
        expect(getJobStatusBadges(createMockJob({ ai_enriched: false }))).toEqual([]);
    });

    it('maps every active flag to its icon badge and label', () => {
        const job = createMockJob({
            ai_enriched: false,
            flagged: true,
            like: true,
            ignored: true,
            seen: true,
            applied: true,
            discarded: true,
            closed: true,
            easy_apply: true,
        });

        expect(getJobStatusBadges(job)).toEqual([
            { key: 'flagged', text: '🚩', title: 'Flagged' },
            { key: 'like', text: '❤️', title: 'Like' },
            { key: 'ignored', text: '🚫', title: 'Ignored' },
            { key: 'seen', text: '👁️', title: 'Seen' },
            { key: 'applied', text: '✅', title: 'Applied' },
            { key: 'discarded', text: '❌', title: 'Discarded' },
            { key: 'closed', text: '🔒', title: 'Closed' },
            { key: 'easy_apply', text: '⚡', title: 'Easy Apply' },
        ]);
    });

    it('keeps the enrichment flags after the interview group', () => {
        const job = createMockJob({ flagged: true, ai_enriched: true, easy_apply: true, interview: true });

        expect(getJobStatusBadges(job).map(badge => badge.key)).toEqual(['flagged', 'interview', 'ai_enriched', 'easy_apply']);
    });

    it('collapses the interview stages into one badge carrying their count', () => {
        const job = createMockJob({
            ai_enriched: false,
            interview_rh: true,
            interview: true,
            interview_tech: false,
            interview_technical_test: true,
            interview_technical_test_done: true,
        });

        expect(getJobStatusBadges(job)).toEqual([{
            key: 'interview',
            text: '4',
            title: 'Interviews: Interview (RH), Interview, Technical Test, Technical Test Done',
        }]);
    });

    it('omits the interview badge when no stage is set', () => {
        const job = createMockJob({ ai_enriched: false, interview_rh: false, interview: false, interview_tech: false });

        expect(getJobStatusBadges(job)).toEqual([]);
    });

    it('treats null flags as unset', () => {
        const job = createMockJob({ ai_enriched: null, flagged: null, interview: null, easy_apply: null });

        expect(getJobStatusBadges(job)).toEqual([]);
    });

    it('omits the flags already constrained by an include or exclude filter', () => {
        const job = createMockJob({
            ai_enriched: true,
            flagged: true,
            applied: true,
            closed: true,
            interview: true,
        });

        expect(getJobStatusBadges(job, { flagged: true, applied: false, interview: false }).map(badge => badge.key))
            .toEqual(['closed', 'ai_enriched']);
    });

    it('keeps the badges whose filter is unset or null', () => {
        const job = createMockJob({ ai_enriched: true, flagged: true, applied: true });

        // A saved configuration can carry null for an unset pill
        const filters = { flagged: null, applied: undefined } as unknown as Partial<JobListParams>;

        expect(getJobStatusBadges(job, filters).map(badge => badge.key))
            .toEqual(['flagged', 'applied', 'ai_enriched']);
    });
});
