import { SKILL_METADATA_ITEMS, type SkillMetadataKey, type SkillMetadataValues } from '../utils/skillMetadata';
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
  values: SkillMetadataValues;
  onToggle: (key: SkillMetadataKey) => void;
}

export const SkillMetadataToggles = ({ values, onToggle }: SkillMetadataTogglesProps) => (
  <div className="skill-metadata-toggles">
    {SKILL_METADATA_ITEMS.map((item) => {
      const active = values[item.key];
      return (
        <button
          key={item.key}
          type="button"
          className={`skill-meta-toggle ${active ? 'active' : 'inactive'}`}
          title={`Toggle ${item.label}`}
          aria-label={`Toggle ${item.label}`}
          aria-pressed={active}
          onClick={() => onToggle(item.key)}
        >
          <span className="skill-meta-toggle-icon">{item.icon}</span>
          {item.label}: {active ? 'On' : 'Off'}
        </button>
      );
    })}
  </div>
);
