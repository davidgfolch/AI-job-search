import { SkillMetadataToggles } from './SkillMetadata';
import type { SkillMetadataKey, SkillMetadataFilterValues } from '../utils/skillMetadata';

const CATEGORY_OPTIONS = ['', 'Programming', 'DevOps', 'Data', 'Cloud', 'Security', 'Frontend', 'Backend', 'Mobile', 'Testing', 'AI/ML', 'Database', 'Architecture', 'Soft Skills', 'Other'];

interface SkillsManagerFiltersProps {
  filterValues: SkillMetadataFilterValues;
  onToggleMetadata: (key: SkillMetadataKey) => void;
  category: string;
  onCategoryChange: (value: string) => void;
  autoLoadMore: boolean;
  onAutoLoadMoreChange: (value: boolean) => void;
  isFetchingNextPage: boolean;
  nameFilter: string;
  onNameFilterChange: (value: string) => void;
  longNamesOnly: boolean;
  onLongNamesOnlyToggle: () => void;
  loadedCount: number;
  totalCount: number;
}

export const SkillsManagerFilters = ({ filterValues, onToggleMetadata, category, onCategoryChange, autoLoadMore, onAutoLoadMoreChange, isFetchingNextPage, nameFilter, onNameFilterChange, longNamesOnly, onLongNamesOnlyToggle, loadedCount, totalCount }: SkillsManagerFiltersProps) => (
  <>
    <div className="filters-section">
      <div className="filter-group">
        <label htmlFor="name-filter">Search by name</label>
        <input
          id="name-filter"
          type="search"
          value={nameFilter}
          onChange={(e) => onNameFilterChange(e.target.value)}
          placeholder="react | vue, angular"
          title="Match any term separated by | or ,"
          className="filter-input"
        />
      </div>
      <button
        type="button"
        className={`btn-secondary${longNamesOnly ? ' active' : ''}`}
        onClick={onLongNamesOnlyToggle}
        aria-pressed={longNamesOnly}
        title="Show names with more than 3 words"
      >
        Names &gt; 3 words
      </button>
      <div className="filter-group">
        <SkillMetadataToggles values={filterValues} onToggle={onToggleMetadata} />
      </div>
      <div className="filter-group category-row">
        <label htmlFor="category-filter">Category</label>
        <select
          id="category-filter"
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          className="filter-select"
        >
          {CATEGORY_OPTIONS.map(cat => (
            <option key={cat} value={cat}>{cat || 'All Categories'}</option>
          ))}
        </select>
      </div>
      <div className="filter-group">
        <label>
          <input
            type="checkbox"
            checked={autoLoadMore}
            onChange={(e) => onAutoLoadMoreChange(e.target.checked)}
            style={{ marginRight: '0.5rem' }}
            aria-label="Load all skills"
          />
          {isFetchingNextPage ? (
            <span className="spinner">·</span>
          ) : null}
          Load all skills ({loadedCount}/{totalCount})
        </label>
      </div>
    </div>
  </>
);
