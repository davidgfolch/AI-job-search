import type { JobListParams } from '../../api/ViewerApi';
import { FILTER_PILLS } from "../../constants";
import HistoryInput from "../../../common/components/core/HistoryInput";
import { FormField } from "../../../common/components/core/FormField";
import { STATUS_ICONS } from "../statusBadges";
import { MODALITY_ALL_ICON, MODALITY_NOT_SET_ICON, modalityIcon } from "./pillIcons";

interface GeneralFiltersProps {
    filters: JobListParams;
    onFiltersChange: (filters: Partial<JobListParams>) => void;
    onOpenSqlEditor: () => void;
}

export function GeneralFilters({ filters, onFiltersChange, onOpenSqlEditor }: GeneralFiltersProps) {
    const handleSearchChange = (search: string) => {
        onFiltersChange({ ...filters, search, page: 1 });
    };

    return (
        <div className="general-filters">
            <FormField id="filter-search" label="Search:" className="compact-filter">
                <HistoryInput
                    id="filter-search"
                    name="filter-search"
                    storageKey="history_search"
                    type="text"
                    placeholder="Search jobs..."
                    value={filters.search || ''}
                    onValueChange={handleSearchChange}
                    className="compact-input"/>
            </FormField>
            <FormField id="days_old" label="Days old:" className="compact-filter">
                <input id="days_old" name="days_old" type="number" value={filters.days_old || ''}
                    onChange={(e) => onFiltersChange({ days_old: parseInt(e.target.value) || undefined })}
                    className="compact-input"/>
            </FormField>
            <FormField id="filter-salary" label="Salary (Regex):" className="compact-filter">
                <HistoryInput id="filter-salary" name="filter-salary"
                    storageKey="history_salary"
                    type="text"
                    value={filters.salary || ''}
                    onValueChange={(val) => onFiltersChange({ salary: val })}
                    className="compact-input"/>
            </FormField>
            <FormField id="filter-sql"
                label={
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'normal', gap: '1rem' }}>
                        <span>SQL Where Filter:</span>
                        <button onClick={onOpenSqlEditor} className="btn-secondary">
                            SQL Editor
                        </button>
                    </div>
                }
                className="compact-filter sql-filter">
                <HistoryInput id="filter-sql" name="filter-sql"
                    storageKey="history_sql"
                    type="text"
                    value={filters.sql_filter || ''}
                    onValueChange={(val) => onFiltersChange({ sql_filter: val })}
                    placeholder="e.g. salary > 50000 AND title LIKE '%Senior%'"
                    className="sql-input"/>
            </FormField>
            <FormField id="sort_field" label="Sort:" className="compact-filter sort-filter">
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <select id="sort_field" name="sort_field"
                        value={filters.order?.split(' ')[0] || 'created'}
                        onChange={(e) => {
                            const newField = e.target.value;
                            const currentDir = filters.order?.split(' ')[1] || 'desc';
                            onFiltersChange({ order: `${newField} ${currentDir}` });
                        }}
                        className="compact-select"
                        aria-label="Sort Field">
                        <option value="created">Created</option>
                        <option value="modified">Modified</option>
                        <option value="salary">Salary</option>
                        <option value="cv_match_percentage">Match %</option>
                    </select>
                    <select id="sort_dir" name="sort_dir" value={filters.order?.split(' ')[1] || 'desc'}
                        onChange={(e) => {
                            const newDir = e.target.value;
                            const currentField = filters.order?.split(' ')[0] || 'created';
                            onFiltersChange({ order: `${currentField} ${newDir}` });
                        }}
                        className="compact-select"
                        aria-label="Sort Direction"
                        style={{ width: '80px' }}>
                        <option value="desc">Desc</option>
                        <option value="asc">Asc</option>
                    </select>
                </div>
            </FormField>
        </div>
    );
}

interface BooleanFilterGroupsProps {
    filters: JobListParams;
    onFiltersChange: (filters: Partial<JobListParams>) => void;
}

export function BooleanFilterGroups({ filters, onFiltersChange }: BooleanFilterGroupsProps) {
    const handlePillClick = (key: keyof JobListParams, value: boolean) => {
        const newValue = filters[key];
        onFiltersChange({ [key]: (newValue === value ? undefined : value) });
    };

    return (
        <div className="boolean-filter-groups">
            <div className="filter-group">
                <div className="filter-pills-row">
                    <div className="pills-section">
                        <span className="section-label">Include:</span>
                        {FILTER_PILLS.map((filter) => (
                            <button key={`${filter.key}-true`}
                                className={`filter-pill ${STATUS_ICONS[filter.key] ? 'has-icon' : ''} ${filters[filter.key] === true ? 'active-true' : ''}`}
                                title={filter.label}
                                onClick={() => handlePillClick(filter.key, true)}>
                                {STATUS_ICONS[filter.key] && <span className="filter-pill-icon" aria-hidden="true">{STATUS_ICONS[filter.key]}</span>}
                                <span className="filter-pill-label">{filter.label}</span>
                            </button>
                        ))}
                    </div>
                </div>
            </div>
            <div className="filter-group">
                <div className="filter-pills-row">
                    <div className="pills-section">
                        <span className="section-label">Exclude:</span>
                        {FILTER_PILLS.map((filter) => (
                            <button key={`${filter.key}-false`}
                                className={`filter-pill ${STATUS_ICONS[filter.key] ? 'has-icon' : ''} ${filters[filter.key] === false ? 'active-false' : ''}`}
                                title={filter.label}
                                onClick={() => handlePillClick(filter.key, false)}>
                                {STATUS_ICONS[filter.key] && <span className="filter-pill-icon" aria-hidden="true">{STATUS_ICONS[filter.key]}</span>}
                                <span className="filter-pill-label">{filter.label}</span>
                            </button>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
}

interface ModalityFilterProps {
    filters: JobListParams;
    onFiltersChange: (filters: Partial<JobListParams>) => void;
    modalityValues?: string[];
}

export function ModalityFilter({ filters, onFiltersChange, modalityValues }: ModalityFilterProps) {
    const handleModalityChange = (value: string) => {
        const current = filters.modality || [];
        const newModality = current.includes(value) ? current.filter(v => v !== value) : [...current, value];
        onFiltersChange({ modality: newModality.length > 0 ? newModality : undefined });
    };

    if (!modalityValues || modalityValues.length === 0) return null;

    return (
        <div className="filter-group modality-filter-group">
            <div className="filter-pills-row">
                <div className="pills-section">
                    <span className="section-label">Modality:</span>
                    <button
                        className={`filter-pill has-icon ${!filters.modality || filters.modality.length === 0 ? 'active-true' : ''}`}
                        title="All"
                        onClick={() => onFiltersChange({ modality: undefined })}>
                        <span className="filter-pill-icon" aria-hidden="true">{MODALITY_ALL_ICON}</span>
                        <span className="filter-pill-label">All</span>
                    </button>
                    <button
                        className={`filter-pill has-icon ${filters.modality?.includes('NULL') ? 'active-true' : ''}`}
                        title="Not set"
                        onClick={() => handleModalityChange('NULL')}>
                        <span className="filter-pill-icon" aria-hidden="true">{MODALITY_NOT_SET_ICON}</span>
                        <span className="filter-pill-label">Not set</span>
                    </button>
                    {modalityValues.map((value) => (
                        <button
                            key={value}
                            className={`filter-pill has-icon ${filters.modality?.includes(value) ? 'active-true' : ''}`}
                            title={value}
                            onClick={() => handleModalityChange(value)}>
                            <span className="filter-pill-icon" aria-hidden="true">{modalityIcon(value)}</span>
                            <span className="filter-pill-label">{value}</span>
                        </button>
                    ))}
                </div>
            </div>
        </div>
    );
}
