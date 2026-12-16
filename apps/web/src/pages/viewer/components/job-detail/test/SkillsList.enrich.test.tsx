import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import SkillsList from '../SkillsList';
import * as useLearnListHook from '../../../../skillsManager/hooks/useLearnList';

const mockSaveSkill = vi.fn();
const mockUpdateSkill = vi.fn();

const setSkills = (skills: Array<{ name: string; enrich_requested?: boolean; ai_enriched?: boolean }>) => {
    (useLearnListHook.useLearnList as unknown as ReturnType<typeof vi.fn>).mockReturnValue({
        learnList: skills,
        saveSkill: mockSaveSkill,
        toggleSkill: vi.fn(),
        isInLearnList: vi.fn(() => true),
        skillExists: (skillName: string) =>
            skills.find(s => s.name.toLowerCase() === skillName.trim().toLowerCase()),
        reorderSkills: vi.fn(),
        removeSkill: vi.fn(),
        updateSkill: mockUpdateSkill,
        isLoading: false,
        error: null,
        fetchSkills: vi.fn(),
    });
};

vi.mock('../../../../skillsManager/hooks/useLearnList', () => ({
    useLearnList: vi.fn(),
}));

describe('SkillsList AI enrichment toggle', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('requests AI enrichment when a skill badge is clicked', () => {
        setSkills([{ name: 'React', enrich_requested: false }]);
        render(<SkillsList skills="React" />);

        fireEvent.click(screen.getByText('React'));

        expect(mockUpdateSkill).toHaveBeenCalledWith('React', { enrich_requested: true });
    });

    it('removes the AI enrichment request when a requested skill badge is clicked', () => {
        setSkills([{ name: 'React', enrich_requested: true }]);
        render(<SkillsList skills="React" />);

        fireEvent.click(screen.getByText('React'));

        expect(mockUpdateSkill).toHaveBeenCalledWith('React', { enrich_requested: false });
    });

    it('applies light-green class when skill is ai_enriched', () => {
        setSkills([{ name: 'React', ai_enriched: true }]);
        render(<SkillsList skills="React" />);

        expect(screen.getByText('React')).toHaveClass('skill-tag-learn');
    });

    it('does not apply light-green class when skill is neither ai_enriched nor enrich_requested', () => {
        setSkills([{ name: 'React', ai_enriched: false, enrich_requested: false }]);
        render(<SkillsList skills="React" />);

        expect(screen.getByText('React')).not.toHaveClass('skill-tag-learn');
    });

    it('creates an unknown skill with AI enrichment requested', () => {
        setSkills([]);
        render(<SkillsList skills="NewSkill" />);

        fireEvent.click(screen.getByText('NewSkill'));

        expect(mockSaveSkill).toHaveBeenCalledWith({ name: 'NewSkill', description: '', learningPath: [], disabled: false, enrich_requested: true });
    });
});
