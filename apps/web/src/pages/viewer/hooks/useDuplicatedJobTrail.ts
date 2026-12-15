import { useState } from 'react';
import { type Job, jobsApi } from '../api/ViewerApi';

/** The chain of duplicates opened from the right panel, and the version shown on the left. */
export const useDuplicatedJobTrail = (selectedJob?: Job | null) => {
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

    const openDuplicatedJob = async (id: number, chain?: Job[]) => {
        try {
            setLeftVersion(null);
            // A chain already carries every hop, so the history shows the path that was skipped over.
            if (chain?.length) { setDuplicatedHistory(history => [...history, ...chain]); return; }
            const duplicated = await jobsApi.getJob(id);
            setDuplicatedHistory(history => [...history, duplicated]);
        } catch (e) { console.error("Failed to load duplicated job", e); }
    };

    const closeDuplicatedJob = () => { setDuplicatedHistory([]); setLeftVersion(null); };

    // Walking back drops the hops after `index`; a left version that is no longer in the trail is dropped too.
    const selectDuplicatedHistory = (index: number) => {
        const kept = duplicatedHistory.slice(0, index + 1);
        setDuplicatedHistory(kept);
        setLeftVersion(version => version && kept.some(job => job.id === version.job.id) ? version : null);
    };

    return { duplicatedJob, duplicatedHistory, leftJob, openDuplicatedJob, selectLeftVersion, closeDuplicatedJob, selectDuplicatedHistory };
};
