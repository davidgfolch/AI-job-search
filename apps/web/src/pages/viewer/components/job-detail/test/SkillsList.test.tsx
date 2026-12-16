import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import SkillsList from '../SkillsList';
import * as useLearnListHook from '../../../../skillsManager/hooks/useLearnList';
import type { ComponentProps } from 'react';
import type { EditSkillModal } from '../../../../skillsManager/components/EditSkillModal';

// Mock the EditSkillModal to avoid rendering the complex modal and simplify testing
vi.mock('../../../../skillsManager/components/EditSkillModal', () => ({
    EditSkillModal: ({ skill, onSave, onClose, onNext, onPrevious, hasNext, hasPrevious }: ComponentProps<typeof EditSkillModal>) => (
        <div data-testid="edit-skill-modal">
            <span data-testid="modal-skill-name">{skill.name}</span>
            <button onClick={() => onSave({ ...skill, description: 'New Desc', learningPath: [{ url: 'link1', source: 'manual' }] })}>Save</button>
            <button onClick={onClose}>Close</button>
            <button onClick={onNext} disabled={!hasNext} data-testid="next-btn">Next</button>
            <button onClick={onPrevious} disabled={!hasPrevious} data-testid="prev-btn">Previous</button>
        </div>
    ),
}));

// Mock useLearnList
const mockSaveSkill = vi.fn();
const mockToggleSkill = vi.fn();
const mockIsInLearnList = vi.fn();
const mockUpdateSkill = vi.fn();
const mockLearnList = [
    { name: 'React', description: 'React Desc', learningPath: [], disabled: false },
    { name: 'Node.js', description: 'Node Desc', learningPath: [], disabled: false }
];

vi.mock('../../../../skillsManager/hooks/useLearnList', () => ({
    useLearnList: vi.fn(() => ({
        learnList: mockLearnList,
        saveSkill: mockSaveSkill,
        toggleSkill: mockToggleSkill,
        isInLearnList: mockIsInLearnList,
        skillExists: (skillName: string) => 
            mockLearnList.find(s => s.name.toLowerCase() === skillName.trim().toLowerCase()),
        reorderSkills: vi.fn(),
        removeSkill: vi.fn(),
        updateSkill: mockUpdateSkill,
        isLoading: false,
        error: null,
        fetchSkills: vi.fn(),
    }))
}));

describe('SkillsList', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        // Reset default mock returns
        mockIsInLearnList.mockReturnValue(false);
    });

    it('renders list of skills', () => {
        render(<SkillsList skills="React, TypeScript, Node.js" />);
        
        expect(screen.getByText('React')).toBeInTheDocument();
        expect(screen.getByText('TypeScript')).toBeInTheDocument();
        expect(screen.getByText('Node.js')).toBeInTheDocument();
    });

    it('does not render modal initially', () => {
        render(<SkillsList skills="React" />);
        expect(screen.queryByTestId('edit-skill-modal')).not.toBeInTheDocument();
    });

    it('opens modal when view detail button is clicked for existing skill', () => {
        // Mock isInLearnList to return true for React
        mockIsInLearnList.mockReturnValue(true);
        render(<SkillsList skills="React" />);
        
        // Find the view detail button
        const viewBtn = screen.getByLabelText('View skill details');
        fireEvent.click(viewBtn);

        expect(mockUpdateSkill).toHaveBeenCalledWith('React', { enrich_requested: true });
        expect(screen.getByTestId('edit-skill-modal')).toBeInTheDocument();
        expect(screen.getByTestId('modal-skill-name')).toHaveTextContent('React'); 
    });

    it('shows view detail button only for database skills', () => {
        // Mock isInLearnList to return false for NewSkill
        mockIsInLearnList.mockReturnValue(false);
        render(<SkillsList skills="NewSkill" />);
        expect(screen.queryByLabelText('View skill details')).not.toBeInTheDocument();

        // Mock isInLearnList to return true for React
        mockIsInLearnList.mockReturnValue(true);
        render(<SkillsList skills="React" />);
        expect(screen.getByLabelText('View skill details')).toBeInTheDocument();
    });

    it('calls saveSkill when save is triggered in modal', () => {
        mockIsInLearnList.mockReturnValue(true);
        render(<SkillsList skills="React" />);
        
        // Open modal
        fireEvent.click(screen.getByLabelText('View skill details'));
        
        // Click save in mock modal
        fireEvent.click(screen.getByText('Save'));

        expect(mockSaveSkill).toHaveBeenCalledWith(expect.objectContaining({
            name: 'React',
            description: 'New Desc',
            learningPath: [{ url: 'link1', source: 'manual' }]
        }));
        
        // Modal should close (or at least state update, checking if it renders null might require rerender or waitFor if it was async, but here it's sync state update)
        expect(screen.queryByTestId('edit-skill-modal')).not.toBeInTheDocument();
    });

    it('closes modal when close is triggered', () => {
        mockIsInLearnList.mockReturnValue(true);
        render(<SkillsList skills="React" />);
        
        // Open modal
        fireEvent.click(screen.getByLabelText('View skill details'));
        expect(screen.getByTestId('edit-skill-modal')).toBeInTheDocument();
        
        // Click close in mock modal
        fireEvent.click(screen.getByText('Close'));
        
        expect(screen.queryByTestId('edit-skill-modal')).not.toBeInTheDocument();
    });

    it('navigates through database skills with case-insensitivity and unique normalized names', () => {
        // Setup: React and Node.js exist in database with different casing. 
        // BSM also exists.
        const dbSkills = [
            { name: 'react', description: 'React Desc', learningPath: [], disabled: false },
            { name: 'Node.js', description: 'Node Desc', learningPath: [], disabled: false },
            { name: 'bsm', description: 'BSM Desc', learningPath: [], disabled: false }
        ];
        
        // Update mock implementation for this specific test case
    // Update mock implementation for this specific test case
        (useLearnListHook.useLearnList as unknown as ReturnType<typeof vi.fn>).mockReturnValue({
            learnList: dbSkills,
            saveSkill: mockSaveSkill,
            toggleSkill: mockToggleSkill,
            isInLearnList: (name: string) => dbSkills.some(s => s.name.toLowerCase() === name.toLowerCase()),
            skillExists: (skillName: string) => 
                dbSkills.find(s => s.name.toLowerCase() === skillName.trim().toLowerCase()),
            reorderSkills: vi.fn(),
            removeSkill: vi.fn(),
            updateSkill: vi.fn(),
            isLoading: false,
            error: null,
            fetchSkills: vi.fn(),
        });


        render(<SkillsList 
            skills="React" 
            allJobSkills="React, Jenkins, Node.js, BSM, bsm" 
        />);
        
        // Open React (which exists as 'react' in DB)
        fireEvent.click(screen.getByLabelText('View skill details')); 
        expect(screen.getByTestId('modal-skill-name')).toHaveTextContent('react');
        
        const nextBtn = screen.getByTestId('next-btn');
        const prevBtn = screen.getByTestId('prev-btn');

        // Initial state: React
        expect(prevBtn).toBeDisabled();
        expect(nextBtn).not.toBeDisabled();
        
        // Click Next - Should go to Node.js (skipping Jenkins since it's not in database)
        fireEvent.click(nextBtn);
        expect(screen.getByTestId('modal-skill-name')).toHaveTextContent('Node.js');
        expect(prevBtn).not.toBeDisabled();
        expect(nextBtn).not.toBeDisabled();

        // Click Next - Should go to BSM (even if it was listed twice in job, it should be unique)
        fireEvent.click(nextBtn);
        expect(screen.getByTestId('modal-skill-name')).toHaveTextContent('bsm');
        expect(nextBtn).toBeDisabled();
        expect(prevBtn).not.toBeDisabled();

        // Click Previous - Should go back to Node.js
        fireEvent.click(prevBtn);
        expect(screen.getByTestId('modal-skill-name')).toHaveTextContent('Node.js');
    });
});
