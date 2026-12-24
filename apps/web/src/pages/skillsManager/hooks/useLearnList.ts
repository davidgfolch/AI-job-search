import { useMutation, useQueryClient, useInfiniteQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo } from 'react';
import { skillsApi, type Skill, type SkillsListParams } from '../api/SkillsManagerApi';
import { normalizeName } from '../utils/skillUtils';
import { matchesNames, patchSkillsCache } from '../utils/skillsCache';

export type { Skill, LearningPathLink, LearningPathSource } from '../api/SkillsManagerApi';

interface UseLearnListFilters {
  verified?: boolean;
  ai_enriched?: boolean;
  enrich_requested?: boolean;
  disabled?: boolean;
  category?: string;
}

interface UseLearnListOptions {
  autoLoadMore?: boolean;
}

/**
 * Custom hook to manage the skills learn list with incremental loading
 */
export const useLearnList = (filters: UseLearnListFilters = {}, { autoLoadMore = true }: UseLearnListOptions = {}) => {
  const queryClient = useQueryClient();

  const {
    data,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    error: queryError,
  } = useInfiniteQuery({
    queryKey: ['skills', filters],
    queryFn: async ({ pageParam = 1 }) => {
      const params: SkillsListParams = { page: pageParam, size: 500, ...filters };
      return skillsApi.getSkills(params);
    },
    getNextPageParam: (lastPage) =>
      lastPage.page * lastPage.size < lastPage.total ? lastPage.page + 1 : undefined,
    initialPageParam: 1,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });

  const learnList = useMemo(() => (data?.pages.flatMap((page) => page.items) ?? []) as Skill[], [data]);
  const skillIndex = useMemo(() => new Map(learnList.map(s => [normalizeName(s.name), s])), [learnList]);
  const total = data?.pages?.[0]?.total ?? 0;

  // Automatic recursive loading: when "Load all skills" is checked, iterate
  // through every paginated page until none remain.
  const allLoaded = !hasNextPage;
  useEffect(() => {
    if (!autoLoadMore || allLoaded || isLoading || isFetchingNextPage) return;
    fetchNextPage();
  }, [autoLoadMore, allLoaded, isLoading, isFetchingNextPage, data, fetchNextPage]);

  const error = queryError ? "Failed to load skills from database" : null;

  const { mutate: createSkill } = useMutation({
    mutationFn: skillsApi.createSkill,
    onSuccess: (_name, skill) => patchSkillsCache(queryClient, s => s, skill),
    onError: (err) => { console.error("Failed to create skill", err); }
  });

  const { mutate: updateOne } = useMutation({
    mutationFn: ({ name, updates }: { name: string; updates: Partial<Skill> }) => skillsApi.updateSkill(name, updates),
    onSuccess: (_name, { name, updates }) => {
      const target = normalizeName(name);
      patchSkillsCache(queryClient, skill => normalizeName(skill.name) === target ? { ...skill, ...updates } : skill);
    },
    onError: (err) => { console.error("Failed to update skill", err); }
  });

  const { mutate: updateMany } = useMutation({
    mutationFn: ({ names, updates }: { names: string[]; updates: Partial<Skill> }) => skillsApi.bulkUpdateSkills(names, updates),
    onSuccess: (_result, { names, updates }) => {
      const matches = matchesNames(names);
      patchSkillsCache(queryClient, skill => matches(skill) ? { ...skill, ...updates } : skill);
    },
    onError: (err) => { console.error("Failed to update skills", err); }
  });

  const { mutate: deleteOne } = useMutation({
    mutationFn: skillsApi.deleteSkill,
    onSuccess: (_data, name) => {
      const target = normalizeName(name);
      patchSkillsCache(queryClient, skill => normalizeName(skill.name) === target ? null : skill);
    },
    onError: (err) => { console.error("Failed to delete skill", err); }
  });

  const { mutate: deleteMany } = useMutation({
    mutationFn: skillsApi.bulkDeleteSkills,
    onSuccess: (_result, names) => {
      const matches = matchesNames(names);
      patchSkillsCache(queryClient, skill => matches(skill) ? null : skill);
    },
    onError: (err) => { console.error("Failed to delete skills", err); }
  });

  const skillExists = useCallback((skillName: string): Skill | undefined => skillIndex.get(normalizeName(skillName)), [skillIndex]);

  const toggleSkill = useCallback((skillName: string) => {
    const skill = skillExists(skillName);
    if (skill) updateOne({ name: skillName, updates: { disabled: !skill.disabled } });
    else createSkill({ name: skillName.trim(), description: '', learningPath: [], disabled: false });
  }, [skillExists, createSkill, updateOne]);

  const isInLearnList = useCallback((skillName: string): boolean => {
    const skill = skillExists(skillName);
    return !!skill && !skill.disabled;
  }, [skillExists]);

  const updateSkill = useCallback((name: string, updates: Partial<Skill>) => {
    updateOne({ name, updates });
  }, [updateOne]);

  const updateSkills = useCallback((names: string[], updates: Partial<Skill>) => {
    updateMany({ names, updates });
  }, [updateMany]);

  const removeSkill = useCallback((skillName: string) => {
    if (skillExists(skillName)) deleteOne(skillName);
  }, [skillExists, deleteOne]);

  const removeSkills = useCallback((names: string[]) => {
    deleteMany(names);
  }, [deleteMany]);

  const saveSkill = useCallback((skill: Skill) => {
    if (skillExists(skill.name)) {
      const { name, ...updates } = skill;
      updateOne({ name, updates });
    } else createSkill(skill);
  }, [skillExists, createSkill, updateOne]);

  return {
    learnList, toggleSkill, removeSkill, removeSkills, isInLearnList, updateSkill, updateSkills,
    skillExists, isLoading, error, fetchNextPage, hasNextPage, isFetchingNextPage, total, saveSkill
  };
};
