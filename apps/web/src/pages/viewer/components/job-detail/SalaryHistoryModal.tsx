import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { jobsApi, type Job, type SalaryHistoryEntry } from '../../api/ViewerApi';
import { Modal } from '../../../common/components/core/Modal';
import ConfirmModal from '../../../common/components/core/ConfirmModal';
import { useConfirmationModal } from '../../../common/hooks/useConfirmationModal';
import { useSalaryHistory } from '../../hooks/useSalaryHistory';
import './SalaryHistoryModal.css';

interface SalaryHistoryModalProps {
    job: Job;
    isOpen: boolean;
    onClose: () => void;
    records?: SalaryHistoryEntry[];
}

const formatDate = (d: string) => {
    return new Date(d).toLocaleString(undefined, {
        year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
    });
};

export default function SalaryHistoryModal({ job, isOpen, onClose, records }: SalaryHistoryModalProps) {
    const queryClient = useQueryClient();
    const confirmModal = useConfirmationModal();
    const [deleteError, setDeleteError] = useState<string | null>(null);
    const [editValue, setEditValue] = useState('');
    const [editingEntry, setEditingEntry] = useState<SalaryHistoryEntry | null>(null);
    const { data: fetchedHistory, isLoading } = useSalaryHistory(
        !records && isOpen ? job.id : undefined,
    );
    const history = records ?? fetchedHistory;

    const updateMutation = useMutation({
        mutationFn: async ({ recordId, salary, jobId }: { recordId: string; salary: string; jobId: number }) => {
            await jobsApi.updateSalaryHistoryEntry(recordId, salary);
            if (jobId === job.id) {
                await jobsApi.updateJob(job.id, { salary });
            }
        },
        onSuccess: () => {
            setDeleteError(null);
            setEditingEntry(null);
            queryClient.invalidateQueries({ queryKey: ['salaryHistory', job.id] });
            queryClient.invalidateQueries({ queryKey: ['companySalaryHistory'] });
            queryClient.invalidateQueries({ queryKey: ['jobs'] });
            queryClient.invalidateQueries({ queryKey: ['jobUpdates'] });
        },
        onError: (error: Error) => setDeleteError(error.message),
    });

    const startEdit = (entry: SalaryHistoryEntry) => {
        setEditValue(entry.salary);
        setEditingEntry(entry);
    };

    const cancelEdit = () => setEditingEntry(null);

    const commitEdit = () => {
        if (!editingEntry) return;
        const salary = editValue.trim();
        if (!salary || salary === editingEntry.salary) {
            setEditingEntry(null);
            return;
        }
        updateMutation.mutate({ recordId: editingEntry.id, salary, jobId: editingEntry.job_id });
    };

    const deleteMutation = useMutation({
        mutationFn: (recordId: string) => jobsApi.deleteSalaryHistoryEntry(recordId),
        onSuccess: () => {
            setDeleteError(null);
            queryClient.invalidateQueries({ queryKey: ['salaryHistory', job.id] });
            queryClient.invalidateQueries({ queryKey: ['companySalaryHistory'] });
        },
        onError: (error: Error) => setDeleteError(error.message),
    });

    const handleDelete = (entry: SalaryHistoryEntry) => {
        confirmModal.confirm(
            `Delete the ${entry.salary} entry for ${entry.company_raw}?`,
            () => deleteMutation.mutate(entry.id),
        );
    };

    const pendingId = deleteMutation.isPending ? deleteMutation.variables : undefined;

    return (
        <>
            <Modal isOpen={isOpen} onClose={onClose} title="Salary History" className="expanded" closeOnEscape={!editingEntry}>
                {isLoading && <p>Loading history...</p>}
                {deleteError && <p className="salary-history-error">{deleteError}</p>}
                {!isLoading && (!history || history.length === 0) && (
                    <p>No salary history recorded yet. The background scanner will pick this up.</p>
                )}
                {!isLoading && history && history.length > 0 && (
                    <div className="salary-history-table-container">
                        <table className="salary-history-table">
                            <thead>
                                <tr>
                                    <th>Date</th>
                                    <th>Company</th>
                                    <th>Role</th>
                                    <th>Salary</th>
                                    <th>Source</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {history.map((entry) => (
                                    <tr key={entry.id}>
                                        <td className="salary-history-date">{formatDate(entry.recorded_at)}</td>
                                        <td>{entry.company_raw}</td>
                                        <td>{entry.title}</td>
                                        <td className="salary-history-salary">
                                            <button
                                                className="salary-history-salary-btn"
                                                onClick={() => startEdit(entry)}
                                                title="Edit salary history entry"
                                            >{entry.salary}</button>
                                        </td>
                                        <td>{entry.source}</td>
                                        <td>
                                            <button
                                                className="salary-history-delete-btn"
                                                onClick={() => handleDelete(entry)}
                                                disabled={pendingId === entry.id}
                                                title="Delete salary history entry"
                                            >🗑️</button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Modal>
            <Modal
                isOpen={!!editingEntry}
                onClose={cancelEdit}
                title="Edit salary"
                className="salary-history-edit-modal"
                footer={(
                    <>
                        <button className="modal-button cancel" onClick={cancelEdit}>Cancel</button>
                        <button className="modal-button confirm" onClick={commitEdit} disabled={updateMutation.isPending}>Save</button>
                    </>
                )}
            >
                <label className="salary-history-edit-label" htmlFor="salary-history-edit-input">Salary</label>
                <input
                    id="salary-history-edit-input"
                    className="salary-history-salary-input"
                    aria-label="Salary value"
                    value={editValue}
                    autoFocus
                    disabled={updateMutation.isPending}
                    onChange={(event) => setEditValue(event.target.value)}
                    onKeyDown={(event) => {
                        if (event.key === 'Enter') commitEdit();
                    }}
                />
                <p className="salary-history-edit-hint">Press Enter to save.</p>
            </Modal>
            <ConfirmModal
                isOpen={confirmModal.isOpen}
                title="Delete salary history entry"
                message={confirmModal.message}
                onConfirm={confirmModal.handleConfirm}
                onCancel={confirmModal.close}
            />
        </>
    );
}
