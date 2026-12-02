import { useState } from 'react';
import type { Job } from '../../api/ViewerApi';
import { useCompanySalaryHistory } from '../../hooks/useSalaryHistory';
import SalaryHistoryModal from './SalaryHistoryModal';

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
            <li className="info-row">Salary
                <button className="config-btn salary-toggle-btn" onClick={() => setShowModal(true)} title="View company salary history" aria-label="View company salary history">📊 History</button>
                :&nbsp;
                <span className="salary-value-text">
                    {salaries.slice(0, 3).join(' | ')}{salaries.length > 3 ? '...' : ''}
                </span>
            </li>
            <SalaryHistoryModal job={job} isOpen={showModal} onClose={() => setShowModal(false)} records={history} />
        </>
    );
}