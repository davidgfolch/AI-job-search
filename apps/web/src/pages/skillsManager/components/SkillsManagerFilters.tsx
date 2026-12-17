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
}

export const SkillsManagerFilters = ({ filterValues, onToggleMetadata, category, onCategoryChange, autoLoadMore, onAutoLoadMoreChange, isFetchingNextPage }: SkillsManagerFiltersProps) => (
  <>
    <div className="filters-section">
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
          Load all skills
        </label>
      </div>
    </div>
  </>
);
