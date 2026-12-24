import { SKILL_METADATA_ITEMS, type SkillMetadataKey, type SkillMetadataValues, type SkillMetadataFilterValues, type FilterState } from '../utils/skillMetadata';
import './SkillMetadata.css';

interface SkillMetadataBadgesProps {
  values: SkillMetadataValues;
}

export const SkillMetadataBadges = ({ values }: SkillMetadataBadgesProps) => (
  <div className="skill-metadata-badges">
    {SKILL_METADATA_ITEMS.map((item) => {
      const active = values[item.key];
      const title = active ? item.activeTitle : item.inactiveTitle;
      return (
        <span
          key={item.key}
          className={`skill-meta-badge skill-meta-${item.key} ${active ? 'active' : 'inactive'}`}
          title={title}
          aria-label={title}
        >
          {item.icon}
        </span>
      );
    })}
  </div>
);

interface SkillMetadataTogglesProps {
  values: SkillMetadataFilterValues;
  onToggle: (key: SkillMetadataKey) => void;
}

const filterStateLabels: Record<FilterState, string> = {
  on: 'On',
  off: 'Off',
  all: 'All',
};

const filterStateAriaLabels: Record<FilterState, string> = {
  on: 'Filter: only enabled',
  off: 'Filter: only disabled',
  all: 'Filter: all (no filter)',
};

export const SkillMetadataToggles = ({ values, onToggle }: SkillMetadataTogglesProps) => (
  <div className="skill-metadata-toggles">
    {SKILL_METADATA_ITEMS.map((item) => {
      const state = values[item.key];
      return (
        <button
          key={item.key}
          type="button"
          className={`skill-meta-toggle ${state}`}
          title={`Toggle ${item.label} filter: ${filterStateLabels[state]}`}
          aria-label={`Toggle ${item.label} filter: ${filterStateAriaLabels[state]}`}
          onClick={() => onToggle(item.key)}
        >
          <span className="skill-meta-toggle-icon">{item.icon}</span>
          {item.label}: {filterStateLabels[state]}
        </button>
      );
    })}
  </div>
);
