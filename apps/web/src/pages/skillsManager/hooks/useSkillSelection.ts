import { useState, useCallback } from 'react';

export const useSkillSelection = () => {
  const [selectedNames, setSelectedNames] = useState<Set<string>>(new Set());

  const toggleSelect = useCallback((name: string) => {
    setSelectedNames(prev => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }, []);

  const toggleSelectAll = useCallback((names: string[], checked: boolean) => {
    setSelectedNames(prev => {
      const next = new Set(prev);
      names.forEach(name => (checked ? next.add(name) : next.delete(name)));
      return next;
    });
  }, []);

  const clearSelection = useCallback(() => setSelectedNames(new Set()), []);

  return { selectedNames, toggleSelect, toggleSelectAll, clearSelection };
};
