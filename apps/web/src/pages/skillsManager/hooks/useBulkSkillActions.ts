import { useMemo } from 'react';
import type { Skill } from './useLearnList';

interface UseBulkSkillActionsProps {
  learnList: Skill[];
  selectedNames: Set<string>;
  removeSkill: (name: string) => void;
  updateSkill: (name: string, updates: Partial<Skill>) => void;
  confirm: (message: string, onConfirm: () => void) => void;
  clearSelection: () => void;
}

export const useBulkSkillActions = ({ learnList, selectedNames, removeSkill, updateSkill, confirm, clearSelection }: UseBulkSkillActionsProps) => {
  const selectedSkills = useMemo(() => learnList.filter(skill => selectedNames.has(skill.name)), [learnList, selectedNames]);

  const applyToSelected = (updates: Partial<Skill>) => {
    selectedSkills.forEach(skill => updateSkill(skill.name, updates));
    clearSelection();
  };

  const deleteSelected = () => {
    confirm(`Delete ${selectedSkills.length} selected skill(s) from the database?`, () => {
      selectedSkills.forEach(skill => removeSkill(skill.name));
      clearSelection();
    });
  };

  return {
    selectedSkills,
    deleteSelected,
    unverifySelected: () => applyToSelected({ verified: false }),
    resetCategorySelected: () => applyToSelected({ category: '' }),
  };
};
