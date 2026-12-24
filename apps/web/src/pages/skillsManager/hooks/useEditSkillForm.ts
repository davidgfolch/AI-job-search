import { useState, useEffect, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import type { Skill } from './useLearnList';
import { skillsApi, type LearningPathLink } from "../api/SkillsManagerApi";
import { getSkillMetadataValues, type SkillMetadataKey, type SkillMetadataValues } from '../utils/skillMetadata';

interface UseEditSkillFormProps {
  skill: Skill;
  onSave: (skill: Skill) => void;
  onUpdate?: (skill: Skill) => void;
}

export const useEditSkillForm = ({ skill, onSave, onUpdate }: UseEditSkillFormProps) => {
  const queryClient = useQueryClient();
  const [name, setName] = useState(skill.name || '');
  const [category, setCategory] = useState(skill.category || '');
  const [description, setDescription] = useState(skill.description || '');
  const [learningPath, setLearningPath] = useState<LearningPathLink[]>(skill.learningPath || []);
  const [metadata, setMetadata] = useState<SkillMetadataValues>(getSkillMetadataValues(skill));
  const [newLinkInput, setNewLinkInput] = useState('');
  const [isPolling, setIsPolling] = useState(false);
  const [isReviewingCategory, setIsReviewingCategory] = useState(false);
  
  const isNewSkill = !skill.name;
  const [syncedSkill, setSyncedSkill] = useState(skill);
  if (syncedSkill !== skill) {
    setSyncedSkill(skill);
    setName(skill.name || '');
    setCategory(skill.category || '');
    setDescription(skill.description || '');
    setLearningPath(skill.learningPath || []);
    setMetadata(getSkillMetadataValues(skill));
    setNewLinkInput('');
  }

  const toggleMetadata = (key: SkillMetadataKey) => {
    setMetadata(prev => ({ ...prev, [key]: !prev[key] }));
  };

  const handleSave = useCallback(() => {
    if (!name.trim()) {
        alert("Skill name is required");
        return;
    }
    onSave({
      name,
      category,
      description,
      learningPath,
      disabled: metadata.disabled,
      ai_enriched: metadata.ai_enriched,
      enrich_requested: metadata.enrich_requested,
      verified: metadata.verified,
    });
  }, [name, category, description, learningPath, metadata, onSave]);

  useEffect(() => {
    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        handleSave();
      }
    };
    window.addEventListener('keydown', handleGlobalKeyDown);
    return () => window.removeEventListener('keydown', handleGlobalKeyDown);
  }, [handleSave]);

  const handleAddLink = () => {
    if (newLinkInput.trim()) {
      setLearningPath([...learningPath, { url: newLinkInput.trim(), source: 'manual' }]);
      setNewLinkInput('');
    }
  };

  const handleRemoveLink = (index: number) => {
    const newPath = [...learningPath];
    newPath.splice(index, 1);
    setLearningPath(newPath);
  };

  const handleClearAllLinks = () => {
    setLearningPath([]);
  };

  useEffect(() => {
    if (!isPolling || !name.trim()) return;
    const interval = setInterval(async () => {
      try {
        const latest = await skillsApi.getSkill(name);
        if (latest && latest.ai_enriched && latest.description) {
          setDescription(latest.description);
          if (latest.category) setCategory(latest.category);
          if (latest.learningPath && latest.learningPath.length > 0) {
              setLearningPath(latest.learningPath);
          }
          setMetadata(getSkillMetadataValues(latest));
          setIsPolling(false);
          await queryClient.invalidateQueries({ queryKey: ['skills'] });
        }
      } catch (e) {
        console.error("Polling error:", e);
      }
    }, 10000);
    return () => clearInterval(interval);
  }, [isPolling, name, queryClient]);

  const handleAutoFill = async () => {
    if (!name.trim()) return;
    setIsPolling(true);
    setMetadata(prev => ({ ...prev, ai_enriched: false, enrich_requested: true }));
    await onUpdate?.({ 
        ...skill, 
        name,
        description: '', 
        learningPath,
        ai_enriched: false,
        enrich_requested: true,
        enrich_error: null
    });
  };

  const handleReviewCategory = async () => {
    if (!name.trim()) return;
    setIsReviewingCategory(true);
    try {
      const reviewed = await skillsApi.reviewSkillCategory(name);
      if (reviewed) {
        setCategory(reviewed);
        await queryClient.invalidateQueries({ queryKey: ['skills'] });
      }
    } catch (e) {
      console.error("Category review error:", e);
    } finally {
      setIsReviewingCategory(false);
    }
  };

  const handleReload = async () => {
     if (!name.trim()) return;
     await queryClient.invalidateQueries({ queryKey: ['skills'] });
     try {
         const latest = await skillsApi.getSkill(name);
         if (latest) {
             setDescription(latest.description || '');
             setCategory(latest.category || '');
             setLearningPath(latest.learningPath || []);
             setMetadata(getSkillMetadataValues(latest));
         }
     } catch (e) {
         console.error("Failed to refresh individual skill", e);
     }
  };

  const handleLinkInputKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleAddLink();
  };

  return {
    name,
    setName,
    category,
    setCategory,
    description,
    setDescription,
    learningPath,
    metadata,
    toggleMetadata,
    newLinkInput,
    setNewLinkInput,
    isPolling,
    isReviewingCategory,
    isNewSkill,
    handleAddLink,
    handleRemoveLink,
    handleClearAllLinks,
    handleSave,
    handleAutoFill,
    handleReviewCategory,
    handleReload,
    handleLinkInputKeyDown
  };
};
