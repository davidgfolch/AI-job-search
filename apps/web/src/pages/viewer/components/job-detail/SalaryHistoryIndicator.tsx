import { useState } from 'react';
import type { Job } from '../../api/ViewerApi';
import { useCompanySalaryHistory } from '../../hooks/useSalaryHistory';
import SalaryHistoryModal from './SalaryHistoryModal';
import '../../../skillsManager/components/SkillTag.css';

interface SalaryHistoryIndicatorProps {
    job: Job;
}

export default function SalaryHistoryIndicator({ job }: SalaryHistoryIndicatorProps) {
    const [showModal, setShowModal] = useState(false);
    const { data: history, isLoading } = useCompanySalaryHistory(job.company);

    if (isLoading) {
        return (
            <li className="info-row">Salary: <span className="loading-dots">⏳</span></li>
        );
    }

    if (!history || history.length === 0) return null;

    const salaries = [...new Set(history.map(e => e.salary))];

    return (
        <>
            <li className="info-row">Salary:
                <span className="skill-tag">Historic</span>
                <span className="salary-value-text">
                    {salaries.slice(0, 3).join(' | ')}{salaries.length > 3 ? '...' : ''}
                </span>
                <button className="salary-history-btn" onClick={() => setShowModal(true)} title="View company salary history" aria-label="View company salary history">📈</button>
            </li>
            <SalaryHistoryModal job={job} isOpen={showModal} onClose={() => setShowModal(false)} records={history} />
        </>
    );
}