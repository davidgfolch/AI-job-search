import type { Skill } from '../api/SkillsManagerApi';

export type SkillMetadataKey = 'verified' | 'ai_enriched' | 'enrich_requested' | 'disabled';

export type FilterState = 'on' | 'off' | 'all';

export interface SkillMetadataValues {
  verified: boolean;
  ai_enriched: boolean;
  enrich_requested: boolean;
  disabled: boolean;
}

export interface SkillMetadataFilterValues {
  verified: FilterState;
  ai_enriched: FilterState;
  enrich_requested: FilterState;
  disabled: FilterState;
}

export interface SkillMetadataItem {
  key: SkillMetadataKey;
  label: string;
  icon: string;
  activeTitle: string;
  inactiveTitle: string;
}

export const SKILL_METADATA_ITEMS: SkillMetadataItem[] = [
  { key: 'verified', label: 'Verified', icon: '✓', activeTitle: 'Verified', inactiveTitle: 'Unverified' },
  { key: 'ai_enriched', label: 'AI enriched', icon: 'AI', activeTitle: 'AI enriched', inactiveTitle: 'Not AI enriched' },
  { key: 'enrich_requested', label: 'AI requested', icon: '⏳', activeTitle: 'AI enrich requested', inactiveTitle: 'No AI enrich request' },
  { key: 'disabled', label: 'Disabled', icon: '⏸', activeTitle: 'Disabled', inactiveTitle: 'Enabled' },
];

export const getSkillMetadataValues = (skill: Partial<SkillMetadataValues>): SkillMetadataValues => ({
  verified: skill.verified ?? true,
  ai_enriched: skill.ai_enriched ?? false,
  enrich_requested: skill.enrich_requested ?? false,
  disabled: skill.disabled ?? false,
});

export const toSkillMetadataValues = (skill: Skill): SkillMetadataValues => getSkillMetadataValues(skill);
