import { BOOLEAN_FILTERS } from '../constants';
import { STATUS_ICONS } from './statusBadges';

interface StatusButtonsProps {
    statusState: Record<string, boolean>;
    handleStatusToggle: (key: string) => void;
}

export default function StatusButtons({ statusState, handleStatusToggle }: StatusButtonsProps) {
    return (
        <div className="status-form">
            <div className="status-pills">
                {BOOLEAN_FILTERS.map((filter: { key: string, label: string }) => (
                    <button key={filter.key} className={`status-pill ${STATUS_ICONS[filter.key] ? 'has-icon' : ''} ${statusState[filter.key] ? 'active' : ''}`}
                        onClick={() => handleStatusToggle(filter.key as string)}
                        type="button"
                        title={filter.label}>
                        {STATUS_ICONS[filter.key] && <span className="status-pill-icon" aria-hidden="true">{STATUS_ICONS[filter.key]}</span>}
                        <span className="status-pill-label">{filter.label}</span>
                    </button>
                ))}
            </div>
        </div>
    );
}
