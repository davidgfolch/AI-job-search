import type { InfiniteData, QueryClient } from '@tanstack/react-query';
import type { Skill, SkillsListResponse } from '../api/SkillsManagerApi';
import { normalizeName } from './skillUtils';

type CachedSkills = InfiniteData<Omit<SkillsListResponse, 'items'> & { items: Skill[] }>;

/** Patches cached skill pages in place; an edit that stops matching an active filter stays cached until reload. */
export const patchSkillsCache = (queryClient: QueryClient, transform: (skill: Skill) => Skill | null, insert?: Skill) => {
  queryClient.setQueriesData({ queryKey: ['skills'] }, (old?: CachedSkills) => {
    if (!old?.pages.length) return old;
    let removed = 0;
    let exists = false;
    const insertKey = insert && normalizeName(insert.name);
    const pages = old.pages.map(page => ({
      ...page,
      items: page.items.reduce<Skill[]>((acc, skill) => {
        if (insertKey && normalizeName(skill.name) === insertKey) exists = true;
        const next = transform(skill);
        if (next === null) removed++;
        else acc.push(next);
        return acc;
      }, []),
    }));
    if (insert && !exists) {
      pages[0] = { ...pages[0], items: [insert, ...pages[0].items], total: pages[0].total + 1 };
    } else if (removed > 0) {
      pages[0] = { ...pages[0], total: Math.max(0, pages[0].total - removed) };
    }
    return { ...old, pages };
  });
};

export const matchesNames = (names: string[]) => {
  const targets = new Set(names.map(normalizeName));
  return (skill: Skill) => targets.has(normalizeName(skill.name));
};
