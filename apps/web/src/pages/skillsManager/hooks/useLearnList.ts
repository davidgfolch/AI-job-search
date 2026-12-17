import { useMutation, useQueryClient, useInfiniteQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { skillsApi, type Skill, type SkillsListParams } from '../api/SkillsManagerApi';
import { normalizeName } from '../utils/skillUtils';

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
      const params: SkillsListParams = {
        page: pageParam,
        size: 500,
        ...filters,
      };
      return skillsApi.getSkills(params);
    },
    getNextPageParam: (lastPage) =>
      lastPage.page * lastPage.size < lastPage.total ? lastPage.page + 1 : undefined,
    initialPageParam: 1,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });

  const learnList = (data?.pages.flatMap((page) => page.items) ?? []) as Skill[];
  const total = data?.pages?.[0]?.total ?? 0;

  // Automatic recursive loading: when "Load all skills" is checked, iterate
  // through every paginated page until none remain.
  const allLoaded = !hasNextPage;
  useEffect(() => {
    if (!autoLoadMore || allLoaded || isLoading || isFetchingNextPage) return;
    fetchNextPage();
  }, [autoLoadMore, allLoaded, isLoading, isFetchingNextPage, data, fetchNextPage]);

  const error = queryError ? "Failed to load skills from database" : null;

  const createMutation = useMutation({
    mutationFn: skillsApi.createSkill,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['skills', filters] });
    },
    onError: (err) => {
        console.error("Failed to create skill", err);
    }
  });

  const updateMutation = useMutation({
    mutationFn: ({ name, updates }: { name: string; updates: Partial<Skill> }) =>
      skillsApi.updateSkill(name, updates),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['skills', filters] });
    },
    onError: (err) => {
        console.error("Failed to update skill", err);
    }
  });

  const deleteMutation = useMutation({
    mutationFn: skillsApi.deleteSkill,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['skills', filters] });
    },
    onError: (err) => {
        console.error("Failed to delete skill", err);
    }
  });

  const skillExists = (skillName: string): Skill | undefined => {
    const search = normalizeName(skillName);
    return learnList.find(s => normalizeName(s.name) === search);
  };

  const toggleSkill = async (skillName: string) => {
    const skill = skillExists(skillName);
    if (skill) {
        updateMutation.mutate({ name: skillName, updates: { disabled: !skill.disabled } });
    } else {
        createMutation.mutate({
            name: skillName.trim(),
            description: '',
            learningPath: [],
            disabled: false
        });
    }
  };

  const isInLearnList = (skillName: string): boolean => {
    const skill = skillExists(skillName);
    return !!skill && !skill.disabled;
  };

  const updateSkill = async (name: string, updates: Partial<Skill>) => {
    updateMutation.mutate({ name, updates });
  };

  const removeSkill = async (skillName: string) => {
    const skill = skillExists(skillName);
    if (!skill) return;
    deleteMutation.mutate(skillName);
  };

  return {
      learnList,
      toggleSkill,
      removeSkill,
      isInLearnList,
      updateSkill,
      skillExists,
      isLoading,
      error,
      fetchNextPage,
      hasNextPage,
      isFetchingNextPage,
      total,
      saveSkill: (skill: Skill) => {
        if (skillExists(skill.name)) {
             const { name, ...updates } = skill;
             updateMutation.mutate({ name, updates });
        } else {
             createMutation.mutate(skill);
        }
      }
  };
};
