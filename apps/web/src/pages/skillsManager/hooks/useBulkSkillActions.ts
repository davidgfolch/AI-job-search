import { useMemo } from 'react';
import type { Skill } from './useLearnList';

interface UseBulkSkillActionsProps {
  learnList: Skill[];
  selectedNames: Set<string>;
  removeSkills: (names: string[]) => void;
  updateSkills: (names: string[], updates: Partial<Skill>) => void;
  confirm: (message: string, onConfirm: () => void) => void;
  clearSelection: () => void;
}

export const useBulkSkillActions = ({ learnList, selectedNames, removeSkills, updateSkills, confirm, clearSelection }: UseBulkSkillActionsProps) => {
  const selectedSkills = useMemo(() => learnList.filter(skill => selectedNames.has(skill.name)), [learnList, selectedNames]);
  const names = useMemo(() => selectedSkills.map(skill => skill.name), [selectedSkills]);

  const applyToSelected = (updates: Partial<Skill>) => {
    updateSkills(names, updates);
    clearSelection();
  };

  const deleteSelected = () => {
    confirm(`Delete ${selectedSkills.length} selected skill(s) from the database?`, () => {
      removeSkills(names);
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
