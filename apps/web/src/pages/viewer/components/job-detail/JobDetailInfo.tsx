import { useState } from 'react';
import '../../../skillsManager/components/SkillTag.css';
import ConfirmModal from '../../../common/components/core/ConfirmModal';
import { useConfirmationModal } from '../../../common/hooks/useConfirmationModal';
import { type Job, type AppliedCompanyJob } from '../../api/ViewerApi';
import AppliedJobsWarning from './AppliedJobsWarning';
import SalaryActions from './SalaryActions';
import SkillsList from './SkillsList';
import SalaryHistoryModal from './SalaryHistoryModal';
import SalaryHistoryIndicator from './SalaryHistoryIndicator';
import CvMatchBar from '../../../common/components/core/CvMatchBar';

interface JobDetailInfoProps {
    job: Job;
    appliedCompanyJobs: AppliedCompanyJob[];
    loadingApplied: boolean;
    onUpdate?: (data: Partial<Job>) => void;
    onToggleCalculator: () => void;
}

const formatDateTime = (d: string | null) => {
    if (!d) return '-';
    return new Date(d).toLocaleString(undefined, {
        year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit',
    });
};

const isModified = (created: string | undefined | null, modified: string | undefined | null) => {
    if (!created || !modified) return false;
    const d1 = new Date(created);
    const d2 = new Date(modified);
    return Math.abs(d1.getTime() - d2.getTime()) >= 5 * 60 * 1000;
};

const ModalityPills = ({ modalities, onRemove }: { modalities: string[]; onRemove: (modality: string) => void }) => (
    <span className="modality-pills-detail">
        {modalities.map((m) => (
            <button key={m} type="button" className="skill-tag" title="click to remove & flag as invalid modality"
                onClick={(e) => { e.currentTarget.blur(); onRemove(m); }}>{m}</button>
        ))}
    </span>
);

const buildDeleteUpdate = (job: Job, field: 'salary' | 'hybrid_info', onUpdate?: (data: Partial<Job>) => void) => {
    const currentValue = job[field];
    if (!currentValue || !onUpdate) return;
    const existingComments = job.comments || '';
    const newComment = `aienrich error: ${field} -> ${currentValue}`;
    const updatedComments = existingComments ? `${existingComments}\n${newComment}` : newComment;
    onUpdate({ [field]: null, flagged: true, comments: updatedComments });
};

export default function JobDetailInfo({ job, appliedCompanyJobs, loadingApplied, onUpdate, onToggleCalculator }: JobDetailInfoProps) {
    const [showHistory, setShowHistory] = useState(false);
    const confirmModal = useConfirmationModal();
    const allJobSkills = [job.required_technologies, job.optional_technologies].filter(Boolean).join(', ');

    const handleSalaryDelete = () => buildDeleteUpdate(job, 'salary', onUpdate);
    const handleHybridDelete = () => buildDeleteUpdate(job, 'hybrid_info', onUpdate);
    const handleModalityRemove = (modality: string) => confirmModal.confirm(
        `Remove ${modality} modality? (It will flag the job & prepend a comment)`,
        () => {
            const remaining = (job.modality || []).filter(m => m !== modality);
            const note = `aienrich: invalid modality (${modality})`;
            const existingComments = job.comments || '';
            onUpdate?.({
                flagged: true,
                comments: existingComments ? `${note}\n${existingComments}` : note,
                modality: remaining.length > 0 ? remaining : null,
            });
        },
    );

    return (
        <>
        <ul className="job-info">
            {job.ai_enrich_error && (
                <li className="info-row" style={{ color: 'red' }}>
                    Enrich Error: <span title="Click to copy" onClick={() => navigator.clipboard.writeText(job.ai_enrich_error!)} style={{ cursor: 'pointer' }}>{job.ai_enrich_error}</span>
                    <button className="config-btn" style={{ marginLeft: '1rem', padding: '2px 8px', fontSize: '0.75rem' }} onClick={() => onUpdate?.({ ai_enrich_error: null, ai_enriched: false })}>Force Re-enrich</button>
                </li>
            )}
            {job.company && (
                <li className="info-row">Company: <span>{job.company}</span>
                    {job.synonyms && job.synonyms.length > 0 && (
                        <span className="synonym-hint"> (also known as: {job.synonyms.join(', ')})</span>
                    )}
                    <AppliedJobsWarning appliedJobs={appliedCompanyJobs} loadingApplied={loadingApplied} />
                </li>
            )}
            {job.location && <li className="info-row">Location: <span>{job.location}</span></li>}
            {job.modality && job.modality.length > 0 && <li className="info-row">Modality: <ModalityPills modalities={job.modality} onRemove={handleModalityRemove} /></li>}
            {job.hybrid_info && (
                <li className="info-row hybrid-info-row">Hybrid: <span>{job.hybrid_info}</span>
                    <button
                        className="config-btn salary-toggle-btn salary-delete-btn"
                        onClick={handleHybridDelete}
                        title="Delete hybrid information"
                    >
                        🗑️
                    </button>
                </li>
            )}
            {job.salary ? (
                <li className="info-row job-salary-row">Salary: <span className="salary-value-text">{job.salary}</span>
                    <button className="config-btn salary-toggle-btn" onClick={() => setShowHistory(true)} title="View salary history">📊 History</button>
                    <SalaryActions onToggleCalculator={onToggleCalculator} onUpdate={handleSalaryDelete} />
                    <SalaryHistoryModal job={job} isOpen={showHistory} onClose={() => setShowHistory(false)} />
                </li>
            ) : job.company && <SalaryHistoryIndicator job={job} />}
            {(job.required_technologies || job.optional_technologies) && (
                <li className="info-row">Skills:<ul>
                    {job.required_technologies && <li>Required: <SkillsList skills={job.required_technologies} allJobSkills={allJobSkills} /></li>}
                    {job.optional_technologies && <li>Optional: <SkillsList skills={job.optional_technologies} allJobSkills={allJobSkills} /></li>}
                </ul></li>
            )}
            {job.web_page && (
                <li className="info-row">Source: <span>{job.web_page}</span><ul>
                    {job.created && <li className="info-row"><span>{formatDateTime(job.created)}</span> created</li>}
                    {job.modified && isModified(job.created, job.modified) && <li className="info-row"><span>{formatDateTime(job.modified)}</span> modified</li>}
                </ul></li>
            )}
            {job.client && <li className="info-row">Client: <span>{job.client}</span></li>}
            {job.cv_match_percentage && <li className="info-row cv-match-row">CV Match: <CvMatchBar percentage={job.cv_match_percentage} /></li>}
        </ul>
        <ConfirmModal isOpen={confirmModal.isOpen} message={confirmModal.message}
            onConfirm={confirmModal.handleConfirm} onCancel={confirmModal.close} />
        </>
    );
}
